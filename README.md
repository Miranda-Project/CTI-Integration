# Threat Sharing API

This project provides a **modular threat intelligence integration stack**, designed to connect and synchronize data between **OpenCTI**, **MISP**, and multiple external threat intelligence sources such as OWASP Top 10.  

All components are orchestrated through a single `docker-compose.yml` file for unified deployment and management.

---

## 🧩 Included Components

| Component | Description |
|------------|--------------|
| **misp-api** | A simple web interface and REST API wrapper for interacting with MISP. |
| **openti-to-misp** | Connector that synchronizes threat data from OpenCTI to MISP. |
| **owasp-to-opencti** | Connector that monitors the OWASP Top 10 and pushes updates into OpenCTI. |
| **openti-docker** | Environment and dependencies for OpenCTI service container. |
| **misp** | MISP service deployment folder or configuration. |

---

## 📁 Project Structure

```
threat-feeds-connector/
│
├── misp/                  # Local MISP instance or configs
├── misp-api/              # Web interface & API wrapper for MISP
├── openti-docker/         # OpenCTI Docker setup
├── openti-to-misp/        # Connector: OpenCTI → MISP
├── owasp-to-opencti/      # Connector: OWASP → OpenCTI
│
├── .env                   # Shared environment variables for all services
└── docker-compose.yml     # Unified Docker orchestration
```

---

## ⚙️ Configuration

 **Update `.env` with your instance details:**

   ```bash
   HOST=xxx.xxx.xxx
   OPENCTI_ADMIN_TOKEN=your-opencti-token
   MISP_API_KEY=your-misp-api-key
   ```

   Add additional service variables (e.g., ports, polling intervals) as required by each connector if necessary.

   Every value set to `REPLACE_ME` (in `.env`, the `.env.sample` files, `owasp-to-opencti/config.yml` and the Kubernetes manifests under `deployment/`) is a credential or host you must set before deploying. `OPENCTI_ADMIN_TOKEN` must be a UUIDv4. Hostnames under `example.com` in `deployment/` (Ingresses, external-dns annotations, image registry) should be replaced with your own domain and registry.

---

## 🐳 Deployment

To bring up the full stack with all connectors:

```bash
docker compose --env-file .env up -d --build
```

To view running containers:

```bash
docker ps
```

To view logs from a specific service:

```bash
docker-compose logs -f <service_name>
```

Example:
```bash
docker-compose logs -f owasp-to-opencti
```

---

## 🧠 How It Works

- **OWASP → OpenCTI:** Fetches and syncs OWASP Top 10 vulnerabilities.  
- **OpenCTI → MISP:** Transfers structured threat data to MISP for analysis and sharing.  
- **MISP API UI:** Provides a web dashboard and API layer for interacting with MISP directly.  
- **Unified Compose File:** Ensures all components are networked and configured via environment variables for seamless interoperability.

---

## 🧩 Development

To work on an individual connector:

```bash
cd openti-to-misp
python3 openti_to_misp.py
```

Or rebuild a single Docker service:

```bash
docker-compose up -d --build owasp-to-opencti
```

---

## 🛠 Requirements

- Docker & Docker Compose
- Access to running MISP and OpenCTI instances
- Valid API tokens for both platforms

---

## License

This project is licensed under the [European Union Public Licence v. 1.2 (EUPL-1.2)](LICENSE).

The `misp/` directory contains third-party code (based on misp-docker) that keeps its own licence, GNU GPL v3; see [`misp/LICENSE`](misp/LICENSE).