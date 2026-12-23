# OpenCTI to MISP Connector

This connector synchronizes and feeds threat intelligence data from **[OpenCTI](https://www.opencti.io/)** into **[MISP](https://www.misp-project.org/)**. It enables automatic sharing of IOCs, indicators, and other cyber threat information between both platforms.

---

## 🚀 Features

- Pulls data from OpenCTI and pushes it into MISP.
- Supports Dockerized deployment.
- Easily configurable through environment variables.
- Integrates with the OpenCTI connector framework.

---

## 📁 Project Structure

```
openti-to-misp/
│
├── .dockerignore           # Files and folders ignored by Docker
├── .env.sample             # Example environment configuration
├── docker-compose.yml      # Docker Compose configuration for deployment
├── Dockerfile              # Docker image definition
├── openti_to_misp.py       # Main connector logic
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

   The connector should begin pulling data from OpenCTI and pushing it to MISP.

---

## 🧠 How It Works

- The connector uses the OpenCTI API to fetch entities such as indicators, observables, or reports.
- Data is then translated into MISP-compatible objects and uploaded through the MISP REST API.
- It ensures synchronization and enrichment between both platforms.

---

## 🛠 Requirements
- Access to running OpenCTI and MISP instances with valid API credentials
