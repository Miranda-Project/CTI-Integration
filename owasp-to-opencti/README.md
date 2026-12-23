# OWASP to OpenCTI Connector

This connector automatically retrieves the latest **OWASP Top 10** vulnerabilities and feeds them into **[OpenCTI](https://www.opencti.io/)**.  
It monitors the official OWASP website for updates and synchronizes any changes directly to your OpenCTI instance.

---

## 🚀 Features

- Monitors OWASP Top 10 webpage for updates or changes.
- Automatically pushes new or updated OWASP data to OpenCTI.
- Supports Dockerized deployment for easy integration.
- Configurable via YAML file for flexible setup.

---

## 📁 Project Structure

```
owasp-to-opencti/
│
├── .dockerignore           # Files and folders ignored by Docker
├── config.yml              # Connector configuration file
├── connector.py            # Main connector logic
├── docker-compose.yml      # Docker Compose configuration
├── Dockerfile              # Docker image definition
└── requirements.txt        # Python dependencies
```

---

## 🐳 Deployment (Docker)

1. **Build and run using Docker Compose:**

   ```bash
   docker-compose up -d
   ```

2. **Check logs:**

   ```bash
   docker-compose logs -f
   ```

   The connector will periodically check the OWASP Top 10 page and push updates to OpenCTI when changes are detected.

---

## 🧠 How It Works

- The connector fetches the OWASP Top 10 content using an HTTP request.
- It compares the latest version against the previously stored one.
- If changes are detected, it updates OpenCTI with the new vulnerability information.
- Data is normalized into OpenCTI-compatible entities.

---

## 🛠 Requirements

- Access to a running OpenCTI instance with valid API credentials
