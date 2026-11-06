# WhatsApp gateway

This optional Node.js service sends messages requested by the Omni Chain API through a locally paired WhatsApp
session. It is not required for data-pipeline, analytics or dashboard development.

```powershell
npm install
npm start
```

After scanning the QR code, local authentication state is saved under `auth_info_baileys/`. That directory is
ignored by Git and must never be shared or committed.

Health check: <http://127.0.0.1:5001/health>

The root Docker Compose file runs this service on an internal network. The Compose file in this directory is
only for isolated local gateway testing and exposes port 5001.
