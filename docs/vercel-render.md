# Deploy the NeuroDent demo

Deploy Render first, then Vercel. The browser sends API requests to its own Vercel domain. Vercel forwards /api/* to the Render service, including uploads and downloads. The application uses secure, host-only cookies. The database and JWT credentials stay on Render.

This setup is for demonstrating AI-assisted and manual analysis with authorized, de-identified research images. Registration is open. Do not upload identifying data. Review institutional approval and access controls before involving other users. The free web service can sleep or run out of memory on large images. Free Render Postgres databases expire. Check eligibility, expiry and pricing in Render before applying the Blueprint. Back up work before expiry.

## 1. Render

1. Sign in to [Render](https://dashboard.render.com/) and select **New → Blueprint**. Connect the MANVITH14/NEURODENT repository and select main.
2. Use the root render.yaml. Review the free Python web service and PostgreSQL database. If the free tier is unavailable, review the cost before choosing another plan. Apply the Blueprint.
3. Wait for the service to become healthy. Copy the actual HTTPS URL shown for the web service. Its hostname can include a generated suffix. Verify that visiting /api/health on that URL returns **{"status":"ok"}**. The API root can return 404 because Vercel serves the UI.
4. Keep the web service and database in the same region. The Blueprint generates JWT_SECRET and links the internal DATABASE_URL. Never put either credential in Vercel or Git.

## 2. Vercel

1. [Import the GitHub project](https://vercel.com/new) or select **Add New → Project** and import the existing repository from your account. Use the existing repository for automatic deploys from main.
2. Set **Root Directory** to **frontend**, **Framework Preset** to **Vite**, and **Node.js** to **24.x**. Keep the default install command. The frontend/vercel.ts configuration specifies npm run build and dist.
3. Set **RENDER_API_ORIGIN** to the exact Render web service URL, beginning with https:// and ending with .onrender.com. Omit /api and any path, credentials or query. This is the only Vercel variable required. Set it for Production. Use a separate test service for Preview builds or disable preview builds. Builds without an origin will intentionally fail.
4. Deploy. If the backend address changes, update the variable and redeploy. Confirm that /api/health on the **Vercel** hostname returns the same status as Render.

## 3. Check the application

Create a research account, refresh the page, sign out and sign back in. Try a small de-identified scan first. Check /api/model for ready true. Open the viewer, choose Run AI analysis, compare the overlays against the original and download the PDF. Reopen the saved study and delete it when finished. If the service is waking up, wait for its health endpoint before retrying. The hosting providers may enforce smaller upload or time limits than FastAPI.

The lightweight web service loads the [bundled ONNX model](region-model.md) at startup. If the button is disabled, confirm Render deployed the latest main commit and check /api/model on both domains. Reload the page to refresh the model status. To install fully supervised PyTorch models, see [operations](operations.md) and [research](research.md). Never commit patient scans, secret keys or private checkpoints.
