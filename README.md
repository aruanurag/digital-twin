# Digital Twin Studio

A modular, Flask‑based app for building and chatting with **digital twins** of people, companies/industries, and research entities. You can ingest URLs, documents, and transcripts, then ask questions in grounded or creative mode. The UI is server‑rendered by Flask and uses a lightweight JS layer for interactivity.

---

## What You Can Do

- **Create twins** of different types:
  - Person
  - Company / Industry
  - Research Entity (topic‑focused)
- **Ingest sources** via:
  - URL (auto fetch + extract)
  - PDF / DOCX upload
  - Transcript text
- **Chat in two modes**:
  - Grounded (context‑only)
  - Assisted (context‑first with inference)
- **Compare multiple twins** in one question (multi‑select in chat)
- **See context preview** for the latest answer
- **Persist data** in SQLite or Oracle ADB

---

## Quick Start (Local)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

Open:
- Studio: `http://127.0.0.1:8000/`
- Chat: `http://127.0.0.1:8000/chat`

---

## Admin + Guest Access

- **Guests** are scoped to their session (they only see their own twins).
- **Admin** can see all twins.

Set admin credentials before running:

```bash
export ADMIN_USER="your_admin_user"
export ADMIN_PASS="your_admin_password"
```

Admin login page: `/login`

---

## Environment Variables (Core)

These are required for OCI + ADB deployments. For local dev with SQLite only, you can skip most of these.

```bash
# Storage
DB_BACKEND=adb            # or sqlite
ADB_USER=YOUR_ADB_USER
ADB_PASSWORD=YOUR_ADB_PASSWORD
ADB_DSN=YOUR_ADB_DSN
ADB_WALLET_PASSWORD=YOUR_ADB_WALLET_PASSWORD
ADB_VECTOR_DIM=1536

# Wallet (for ADB mTLS)
ADB_WALLET_DIR=/path/to/wallet
ADB_WALLET_ZIP_B64=<base64 wallet zip>

# OCI GenAI
OCI_GENAI_ENDPOINT=https://inference.generativeai.YOUR_REGION.oci.oraclecloud.com
OCI_GENAI_MGMT_ENDPOINT=https://generativeai.YOUR_REGION.oci.oraclecloud.com
OCI_COMPARTMENT_ID=ocid1.compartment.oc1..YOUR_COMPARTMENT_OCID
OCI_MODEL_ID=ocid1.generativeaimodel.oc1.YOUR_REGION.YOUR_MODEL_OCID
OCI_EMBEDDING_MODEL_ID=ocid1.generativeaimodel.oc1.YOUR_REGION.YOUR_EMBEDDING_MODEL_OCID

# Admin
ADMIN_USER=your_admin_user
ADMIN_PASS=your_admin_password
```

---

## Cloud Resources You’ll Need (OCI)

To deploy this app on OCI, you’ll need:

1. **Container Registry (OCIR)**
   - Namespace + repo for the image

2. **Container Instance**
   - Shape: `CI.Standard.A1.Flex` (or any available CI shape)
   - Subnet (private recommended)

3. **Autonomous Database (ADB)**
   - ADB Serverless (JSON / TP / etc.)
   - Wallet downloaded and passworded

4. **OCI Generative AI**
   - Inference endpoint (region specific)
   - Model OCIDs for chat + embeddings

5. **VCN + Subnet**
   - For the container instance

6. **Load Balancer (Optional but recommended)**
   - Provides a stable public endpoint

7. **IAM Policies (if using OCI GenAI)**
   - Dynamic group for container instance
   - Policy: `use generative-ai-family` in compartment

---

## Deployment (OCI)

We include a helper script:

```bash
./backend/push_ocir.sh
```

What it does:
- Builds and pushes the Docker image to OCIR
- Deletes any existing container instance with the same name
- Creates a new container instance with env vars

Before running, **update the placeholders** at the top of the script:

- OCIR namespace / repo
- ADB credentials + wallet path
- OCI model OCIDs
- Admin credentials

Then run:

```bash
cd backend
./push_ocir.sh
```

---

## Features (How to Use)

**Create a twin**
- Choose type (Person / Company / Research)
- Add name + description

**Ingest sources**
- URL: just paste the link
- Document: upload PDF / DOCX
- Transcript: paste text

**Chat**
- Pick one or more twins
- Ask your question
- Compare answers side‑by‑side

**Context preview**
- Click “Show Context” to see the retrieved chunks

---

## Screenshots

Add screenshots here after you capture them:

```
![Studio](docs/screenshots/studio.png)
![Chat](docs/screenshots/chat.png)
![Multi-Select](docs/screenshots/multi-select.png)
```

---

## Security Notes

- Never commit real passwords, wallet files, or tokens.
- Keep `.env`, wallet files, and any export scripts out of git.
- This repo should only contain **placeholders** for secrets.

---

## Troubleshooting

- **403 on URL ingest**: Some sites block scraping. Try “paste text” or a different source.
- **Empty chat results**: Check your embedding model OCID and region.
- **ADB connection errors**: Verify wallet + password + DSN and mTLS settings.
- **Container Instance fails**: Check the work request error for the CI create.
