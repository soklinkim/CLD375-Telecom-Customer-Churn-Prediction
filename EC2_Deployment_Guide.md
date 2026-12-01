# Telco Churn — Push to GitHub, Deploy on AWS EC2, Test with Postman

**Flow:** Colab (train model) → **GitHub** (store code) → **EC2** (clone and run API) → **Postman** (test and screenshot)

## What's in the project
| File | Purpose |
|---|---|
| `Telco_Churn_Final_Project.ipynb` | Colab notebook: cleaning → feature selection → stratified split → SMOTE (train only) → 7 models → stacking → save model → test EC2 API |
| `dataset/Telco_customer_churn.csv` | Dataset |
| `deploy/app.py` | Flask REST API (backend) that loads the model |
| `deploy/templates/index.html` | Web form to demo predictions in the browser |
| `deploy/churn-api.service` | Keeps the API running on EC2 (auto-restart / start on reboot) |
| `deploy/churn_model.pkl`, `model_meta.json`, `requirements.txt` | Files produced by the notebook (Step 6) |

---

## PART A — Run the notebook in Google Colab

> ✅ The 3 model files are already in `deploy/`. Repeat steps 1–4 only if you retrain. You still need step 5 for your documentation.

1. Go to https://colab.research.google.com → **File → Upload notebook** → choose `Telco_Churn_Final_Project.ipynb`.
2. **Runtime → Run all.** When the file picker appears (Step 1), upload `Telco_customer_churn.csv`.
3. Wait ~3–5 min. **Do not run the Step 7 cells yet** — they fail until EC2 is up (that's expected).
4. Step 6 downloads `churn_model.pkl`, `model_meta.json`, `requirements.txt`. Put all 3 into `deploy/`.
5. Screenshot each step's output (see the checklist at the end). Then **File → Download → Download .ipynb** so you have a copy **with outputs** to push to GitHub.

> ⚠️ The model file and `requirements.txt` must come from the **same** Colab run. A different scikit-learn version on EC2 can fail to load the model.

---

## PART B — Push the code to GitHub

Repository: `https://github.com/soklinkim/CLD375-Telecom-Customer-Churn-Prediction` (currently empty).

Open **PowerShell** (or the VS Code terminal) and go to the project folder:
```powershell
cd "C:\Users\Asus\Documents\CLD 375 Final\CLD375-Telecom-Customer-Churn-Prediction"
```

### B1. Copy the notebook into the project
The notebook is in the other folder, so it isn't part of the repository yet.
```powershell
Copy-Item "..\Telco_Churn_Final_Project\Telco_Churn_Final_Project.ipynb" .
```
If you downloaded a newer copy with outputs from Colab (Part A, step 5), copy that file here instead, with the same name.

### B2. Create `.gitignore`
This stops your SSH key and temporary files from being uploaded.
```powershell
Set-Content -Path .gitignore -Encoding ascii -Value "*.pem", "venv/", "__pycache__/", ".ipynb_checkpoints/"
```

### B3. Commit
```powershell
git add .
git status
```
Check the list: it should show the notebook, the guide, `.gitignore`, `dataset/` and `deploy/` (including `churn_model.pkl`, about 24 MB — under GitHub's limit). **No `.pem` file.**
```powershell
git commit -m "Add churn prediction notebook, Flask API and EC2 deployment files"
```
> If Git says *"Please tell me who you are"*, run `git config --global user.name "Your Name"` and `git config --global user.email "your-github-email"`, then commit again.

### B4. Push
```powershell
git push -u origin main
```
If a sign-in window appears, log in to GitHub in the browser.

### B5. Verify
Open the repository page in your browser and refresh. 📸 **Screenshot** it showing the files and the commit.

> **Public or private?** A **public** repo is the easiest for EC2 and for your professor to view. If it must stay private, see the note in Part D.

---

## PART C — Launch the EC2 instance

1. AWS Console → **EC2 → Launch instance**.
2. **Name:** `churn-ml-server`
3. **AMI:** Ubuntu Server 24.04 LTS (Free tier eligible)
4. **Instance type:** `t2.micro` or `t3.micro` (free tier). `t3.small` is smoother if allowed.
5. **Key pair:** Create new → name `churn-key` → type RSA → format `.pem` → download. Keep it **outside** the project folder.
6. **Network settings → Edit → Security group rules:**
   | Type | Port | Source |
   |---|---|---|
   | SSH | 22 | My IP |
   | Custom TCP | **5000** | Anywhere (0.0.0.0/0) |
7. **Storage:** 12 GB gp3 → **Launch instance**.
8. Open the instance → copy the **Public IPv4 address** (e.g. `3.110.45.12`). Below this is written as `EC2_IP` — replace it with your real address everywhere.

📸 **Screenshot:** the instance in "Running" state and the security group inbound rules.

---

## PART D — Connect and get the code from GitHub

### D1. Connect with SSH
In PowerShell, go to the folder that holds the key (usually Downloads):
```powershell
cd $env:USERPROFILE\Downloads
ssh -i churn-key.pem ubuntu@EC2_IP
```
Type `yes` the first time. The prompt changes to `ubuntu@ip-...` — every command from here until Part F runs **on EC2**.

If SSH says the key is "too open", run this in PowerShell, then try again:
```powershell
icacls churn-key.pem /inheritance:r
icacls churn-key.pem /grant:r "$($env:USERNAME):(R)"
```

### D2. Clone the repository
```bash
sudo apt update
sudo apt install -y git python3-pip python3-venv
cd ~
git clone https://github.com/soklinkim/CLD375-Telecom-Customer-Churn-Prediction.git
```

### D3. Copy the app into its run folder
The service file expects the app in `/home/ubuntu/churn-app`.
```bash
mkdir -p ~/churn-app
cp -r ~/CLD375-Telecom-Customer-Churn-Prediction/deploy/. ~/churn-app/
ls ~/churn-app
```
You should see `app.py`, `churn-api.service`, `churn_model.pkl`, `model_meta.json`, `requirements.txt`, `templates`.

📸 **Screenshot:** the `git clone` and `ls` output.

> **Private repo only:** `git clone` asks for a username and password. The password must be a **personal access token**, not your GitHub password: GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → select this repo only → Contents: **Read-only**. Don't show the token in screenshots.

---

## PART E — Install and run the API

### E1. Install the Python packages
```bash
cd ~/churn-app
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```
This takes a few minutes.

> **If `pip install` fails** with "No matching distribution": edit the file (`nano requirements.txt`), keep the `scikit-learn==...` and `imbalanced-learn==...` pins, remove the version numbers from numpy/pandas/scipy/joblib, and run the install again.

> `imbalanced-learn` is required because the saved pipeline contains the SMOTE step. SMOTE only runs during training, so API inputs are never resampled.

### E2. Check that the model loads
```bash
python -c "import joblib; m=joblib.load('churn_model.pkl'); print('Model OK')"
```

### E3. Run it as a service (keeps running after you close the terminal)
```bash
sudo cp churn-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now churn-api
sudo systemctl status churn-api
```
It should show **active (running)**. Press `q` to exit.

📸 **Screenshot:** `Model OK` and the `systemctl status` output.

### E4. Quick check from the server
```bash
curl http://localhost:5000/health
```
Expected: `"status": "ok"` and `"model_loaded": true`. If it fails right away, wait a few seconds for the model to load and try again.

---

## PART F — Test with Postman (screenshot each test)

### F1. Setup
1. Install the **Postman desktop app** from https://www.postman.com/downloads/ and open it.
2. **Collections → + → Blank collection**, name it `Churn API Tests`.
3. Click the collection → **Variables** tab → add `base_url` with value `http://EC2_IP:5000` → **Save**.
4. For each test below: **Add request** in the collection → name it → set the method and URL → **Save** → **Send**.

For POST requests: **Body → raw →** choose **JSON** in the dropdown, then paste the body.

> 📸 In each screenshot, make sure these are visible: **request name, method, URL, request body, status code and response body.** To show your real EC2 address in the picture, hover over `{{base_url}}`, or type `http://EC2_IP:5000` directly in the URL bar. `Win + Shift + S` takes a screenshot on Windows.

### Test 1 — Health check
**GET** `{{base_url}}/health`

Expected: **200 OK**, `"status": "ok"`, `"model_loaded": true`.

### Test 2 — Model information
**GET** `{{base_url}}/model-info`

Expected: **200 OK**, features, allowed values and test metrics.

### Test 3 — High-risk customer
**POST** `{{base_url}}/predict`
```json
{
  "Tenure Months": 2,
  "Monthly Charges": 95.5,
  "Total Charges": 191,
  "Senior Citizen": "Yes",
  "Partner": "No",
  "Dependents": "No",
  "Multiple Lines": "Yes",
  "Internet Service": "Fiber optic",
  "Online Security": "No",
  "Online Backup": "No",
  "Device Protection": "No",
  "Tech Support": "No",
  "Streaming TV": "Yes",
  "Streaming Movies": "Yes",
  "Contract": "Month-to-month",
  "Paperless Billing": "Yes",
  "Payment Method": "Electronic check"
}
```
Expected: **200 OK**, `"prediction": "Churn"`, `"churn_probability": 0.9479`, `"risk_level": "High"`.

### Test 4 — Low-risk customer
**POST** `{{base_url}}/predict`
```json
{
  "Tenure Months": 60,
  "Monthly Charges": 65,
  "Total Charges": 3900,
  "Senior Citizen": "No",
  "Partner": "Yes",
  "Dependents": "Yes",
  "Multiple Lines": "No",
  "Internet Service": "DSL",
  "Online Security": "Yes",
  "Online Backup": "Yes",
  "Device Protection": "Yes",
  "Tech Support": "Yes",
  "Streaming TV": "No",
  "Streaming Movies": "No",
  "Contract": "Two year",
  "Paperless Billing": "No",
  "Payment Method": "Credit card (automatic)"
}
```
Expected: **200 OK**, `"prediction": "Stay"`, `"churn_probability": 0.0299`, `"risk_level": "Low"`.

### Test 5 — Batch prediction
**POST** `{{base_url}}/predict_batch`
```json
[
  {"Tenure Months":2,"Monthly Charges":95.5,"Total Charges":191,"Senior Citizen":"Yes","Partner":"No","Dependents":"No","Multiple Lines":"Yes","Internet Service":"Fiber optic","Online Security":"No","Online Backup":"No","Device Protection":"No","Tech Support":"No","Streaming TV":"Yes","Streaming Movies":"Yes","Contract":"Month-to-month","Paperless Billing":"Yes","Payment Method":"Electronic check"},
  {"Tenure Months":60,"Monthly Charges":65,"Total Charges":3900,"Senior Citizen":"No","Partner":"Yes","Dependents":"Yes","Multiple Lines":"No","Internet Service":"DSL","Online Security":"Yes","Online Backup":"Yes","Device Protection":"Yes","Tech Support":"Yes","Streaming TV":"No","Streaming Movies":"No","Contract":"Two year","Paperless Billing":"No","Payment Method":"Credit card (automatic)"}
]
```
Expected: **200 OK**, `"count": 2`, first prediction `Churn`, second `Stay`.

### Test 6 — Invalid input
**POST** `{{base_url}}/predict`
```json
{
  "Tenure Months": "abc",
  "Contract": "Ten year"
}
```
Expected: **400 Bad Request**, `"error": "Invalid input"` with a list of problems.

### Test 7 — Wrong method
**GET** `{{base_url}}/predict`

Expected: **405 Method Not Allowed**.

### Test 8 — Unknown endpoint
**GET** `{{base_url}}/abc`

Expected: **404 Not Found**.

> Tests 6–8 are **supposed** to return errors. They show that the API handles bad requests correctly.

### F2. Server logs (proof the requests reached EC2)
In the SSH terminal:
```bash
sudo journalctl -u churn-api -n 30 --no-pager
```
📸 **Screenshot** the `predict -> Churn` and `predict -> Stay` lines.

### F3. Browser and Colab (extra end-to-end proof)
- Open `http://EC2_IP:5000` → "Load high-risk example" → **Predict churn**, then the low-risk example. 📸
- In Colab Step 7 set `EC2_URL = 'http://EC2_IP:5000'` and run the 3 cells. 📸

---

## Updating the code later
1. On your laptop: `git add .` → `git commit -m "describe the change"` → `git push`
2. On EC2:
```bash
cd ~/CLD375-Telecom-Customer-Churn-Prediction
git pull
cp -r deploy/. ~/churn-app/
sudo systemctl restart churn-api
```
If `requirements.txt` changed, run `~/churn-app/venv/bin/pip install -r ~/churn-app/requirements.txt` before the restart.

---

## API reference
| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Web form |
| GET | `/health` | Service & model status |
| GET | `/model-info` | Features, allowed values, test metrics |
| POST | `/predict` | Predict for one customer (JSON object) |
| POST | `/predict_batch` | Predict for a list of customers (JSON array) |

Error codes: `400` invalid/missing input · `404` unknown endpoint · `405` wrong method · `500` prediction failure.

---

## Troubleshooting
| Problem | Fix |
|---|---|
| `git push` rejected or `403` | Sign in with the account that owns the repo. Windows: Credential Manager → Windows Credentials → remove `git:https://github.com`, then push again. |
| `git clone` says "Authentication failed" or "not found" | The repo is private — use a token (Part D) or make it public. |
| Postman: `ETIMEDOUT` / request hangs | Security group needs inbound **Custom TCP 5000 from 0.0.0.0/0**. Check the IP. Some school networks block port 5000 — try a phone hotspot. |
| Postman: `ECONNREFUSED` | The service isn't running: `sudo systemctl status churn-api`. |
| Postman: SSL error | Use `http://`, not `https://`. |
| Postman: "Request body must be valid JSON" | Body → raw → select **JSON**, and check for missing commas or quotes. |
| `ssh: Connection timed out` | Your IP may have changed; edit the SSH rule and pick "My IP" again. |
| `Permission denied (publickey)` | Username is `ubuntu`; check the `.pem` path. |
| `ModuleNotFoundError: imblearn` | `pip install imbalanced-learn==<version in requirements.txt>` inside the venv. |
| `AttributeError` / unpickling error | scikit-learn on EC2 ≠ Colab version. Install the version in `requirements.txt`. |
| Service won't start | `sudo journalctl -u churn-api -n 50`. Check the folder is `/home/ubuntu/churn-app`. |
| Out of memory on t2.micro | Change `--workers 2` to `--workers 1` in `/etc/systemd/system/churn-api.service`, then `daemon-reload` and `restart`. |
| Public IP changed | It changes after Stop/Start. Update `base_url` in Postman. |

**After grading:** stop or terminate the instance to avoid charges.

---

## Documentation checklist (maps to the rubric)
**Dataset & Preprocessing (15)** — Notebook Steps 1–2: shape/info/describe, missing-value table + chart, the 11 blank `Total Charges` (tenure 0 → filled with 0), duplicate check, constant columns, IQR table + boxplots, EDA charts, One-Hot encoding and scaling, stratified 80/20 split, SMOTE class-distribution table + chart.
**Feature Selection** — Step 3: drop table (IDs, constants, location, leakage columns), Chi-square table, Mutual Information chart, 17 final features, target = `Churn Value`.
**Models (15)** — Step 4: 7 models with SMOTE, metrics table, no-SMOTE vs SMOTE comparison, 7 confusion matrices, why these metrics instead of accuracy alone.
**Meta-Classifier** — Step 5: top-3 base models → Logistic Regression meta-model, out-of-fold predictions (cv=5), comparison chart, 2 user-input tests.
**AWS Deployment (10)** — GitHub repo page (B5), instance and security group (C), `git clone` (D), `Model OK` and `systemctl status` (E).
**End-to-end testing (10)** — Postman Tests 1–8, server logs, browser form, Colab Step 7.
