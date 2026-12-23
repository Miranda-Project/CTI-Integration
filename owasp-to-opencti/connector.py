import os, json, uuid, time, yaml, certifi, hashlib, requests, re
from bs4 import BeautifulSoup
from pycti import OpenCTIConnectorHelper
from urllib.parse import urljoin

ANCHOR_RX = re.compile(r'^(A0[1-9]|A10):\d{4}\s*[–-]\s*.+$')
config_path = os.path.join(os.path.dirname(__file__), "config.yml")

class OwaspTop10LiveConnector:
    def __init__(self):
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        self.helper = OpenCTIConnectorHelper(cfg)
        self.config = cfg
        self.base_url = "https://owasp.org/Top10/2025/"
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "OWASP-Connector/1.0"})
        http_cfg = (cfg.get("http") or {})
        self.verify = http_cfg.get("verify_ssl", True)
        self.ca_bundle = http_cfg.get("ca_bundle")
        self.state_path = self.config.get("state_path", "owasp_state.json")
        self.items = []

    def _verify_param(self):
        return self.ca_bundle or (certifi.where() if self.verify else False)

    def _stable_stix_id(self, external_id: str) -> str:
        # Same OWASP item always yields the same STIX ID
        return f"attack-pattern--{uuid.uuid5(uuid.NAMESPACE_URL, 'OWASP:' + external_id)}"

    def _load_state(self):
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_state(self, data):
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def fetch_owasp_top10(self):
        r = self.session.get(self.base_url, timeout=30, verify=self._verify_param())
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        items = []
        for a in soup.find_all("a"):
            text = a.get_text(strip=True)
            if not text or not ANCHOR_RX.match(text):
                continue
            title = text.replace(" – ", "-").replace("–", "-")  # normalize dash
            href = a.get("href", "")
            url = urljoin(self.base_url, href)

            # external_id like A01:2021
            m = re.match(r'^((?:A0[1-9]|A10):\d{4})\s*-\s*(.+)$', title)
            ext_id = m.group(1) if m else title.split("-", 1)[0]

            items.append({
                "id": ext_id,          # external_id for de-dup
                "title": title,        # A01:2021-Broken Access Control
                "url": url,            # hyperlink for description
            })

        seen, ordered = set(), []
        for it in items:
            if it["id"] not in seen:
                seen.add(it["id"])
                ordered.append(it)
        self.items = ordered[:10]

    def _current_digest(self):
        blob = "|".join(f"{e['id']}|{e['title']}|{e['url']}" for e in self.items)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def enrich_and_upload(self):
        state = self._load_state()
        digest = self._current_digest()
        first_run = not state.get("initialized", False)

        # Only skip when NOT first run and nothing changed
        if not first_run and state.get("digest") == digest:
            self.helper.log_info("No OWASP Top 10 changes detected; skipping upload.")
            return

        for e in self.items:
            stix_id = self._stable_stix_id(e["id"])
            name = e["title"]  # e.g., "A01:2021-Broken Access Control"
            description = e["url"]  # hyperlink as description

            self.helper.log_info(f"Upserting: {name}")
            self.helper.api.attack_pattern.create(
                name=name,
                description=description,
                external_references=[{
                    "source_name": "OWASP",
                    "external_id": e["id"],  # A01:2021
                    "url": e["url"]
                }],
                x_opencti_stix_ids=[stix_id],  # stable id -> no dupes
                update=self.config.get("update_existing_data", True),  # upsert if exists
                confidence=self.config.get("confidence_level", 50),
            )
            time.sleep(0.2)

        # Mark first run done and store the latest digest
        self._save_state({"initialized": True, "digest": digest})

    def run_once(self):
        self.helper.log_info("Starting OWASP Top 10 Live Sync Connector")
        self.fetch_owasp_top10()
        if self.items:
            self.enrich_and_upload()
        self.helper.log_info("Connector run complete")


if __name__ == "__main__":
    connector = OwaspTop10LiveConnector()
    while True:
        try:
            connector.run_once()
        except Exception as e:
            connector.helper.log_error(f"Run failed: {e}", exc_info=True)
        time.sleep(1800) # 30 minutes
