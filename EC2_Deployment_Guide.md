# Telco Churn — Run in Colab & Deploy on AWS EC2 (Step by Step)

## What you have
| File | Purpose |
|---|---|
| `Telco_Churn_Final_Project.ipynb` | Colab notebook: cleaning → feature selection → stratified split → SMOTE (train only) → 7 models → stacking → save model → test EC2 API |
| `deploy/app.py` | Flask REST API (backend) that loads the model |
| `deploy/templates/index.html` | Web form to demo predictions in the browser |
| `deploy/churn-api.service` | Keeps the API running on EC2 (auto-restart / start on reboot) |

Files produced by the notebook (Step 6): `churn_model.pkl`, `model_meta.json`, `requirements.txt`.

---

## PART A — Run the notebook in Google Colab

1. Go to https://colab.research.google.com → **File → Upload notebook** → choose `Telco_Churn_Final_Project.ipynb`.
2. **Runtime → Run all.** When the file picker appears (Step 1), upload `Telco_customer_churn.csv`.
3. Wait ~3–5 min (SVM + stacking take the longest). **Do not run the Step 7 cells yet** — they will fail until EC2 is up (that's expected).
4. Step 6 downloads 3 files to your computer: `churn_model.pkl`, `model_meta.json`, `requirements.txt`.
   - If the browser blocks multiple downloads, click "Allow", or get them from the 📁 Files panel (right-click → Download).
5. Put these 3 files into the `deploy/` folder next to `app.py`. Your folder should look like:
   ```
   deploy/
   ├── app.py
   ├── churn-api.service
   ├── churn_model.pkl
   ├── model_meta.json
   ├── requirements.txt
   └── templates/
       └── index.html
   ```
6. Take screenshots of each step's output for your documentation (see the checklist at the end).

> ⚠️ Always use the model file from **your** Colab run. `requirements.txt` pins the exact scikit-learn version Colab used — a different version on EC2 can fail to load the model.

---

## PART B — Launch the EC2 instance

1. AWS Console → **EC2 → Launch instance**.
2. **Name:** `churn-ml-server`
3. **AMI:** Ubuntu Server 24.04 LTS (Free tier eligible)
4. **Instance type:** `t2.micro` or `t3.micro` (free tier). `t3.small` is smoother if allowed.
5. **Key pair:** Create new → name `churn-key` → type RSA → format `.pem` → download (keep it safe).
6. **Network settings → Edit → Security group rules:**
   | Type | Port | Source |
   |---|---|---|
   | SSH | 22 | My IP |
   | Custom TCP | **5000** | Anywhere (0.0.0.0/0) |
7. **Storage:** 8–15 GB gp3 → **Launch instance**.
8. Open the instance → copy the **Public IPv4 address** (e.g. `3.110.45.12`). Below this is written as `EC2_IP`.

---

## PART C — Upload files to EC2

Open a terminal (**macOS/Linux:** Terminal · **Windows:** PowerShell) in the folder that contains `churn-key.pem` and `deploy/`.

**macOS/Linux only** — restrict the key's permissions:
```bash
chmod 400 churn-key.pem
```
**Windows** — if SSH says the key is "too open":
```powershell
icacls churn-key.pem /inheritance:r
icacls churn-key.pem /grant:r "$($env:USERNAME):(R)"
```

Upload the whole folder (it will become `/home/ubuntu/churn-app`):
```bash
scp -i churn-key.pem -r deploy ubuntu@EC2_IP:/home/ubuntu/churn-app
```
(Type `yes` the first time.) *Alternative:* EC2 → Connect → **EC2 Instance Connect** gives a browser terminal, but it can't upload files — use `scp` or WinSCP for uploading.

---

## PART D — Set up the server

Connect:
```bash
ssh -i churn-key.pem ubuntu@EC2_IP
```

Install Python tools and create a virtual environment:
```bash
sudo apt update
sudo apt install -y python3-pip python3-venv
cd ~/churn-app
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

> **If `pip install` fails** with "No matching distribution" (Colab's Python version differs from EC2's): edit `requirements.txt` (`nano requirements.txt`) and keep **only** the `scikit-learn==X.Y.Z` and `imbalanced-learn==X.Y.Z` pins; remove the version numbers from numpy/pandas/scipy/joblib. Then run `pip install -r requirements.txt` again. scikit-learn and imbalanced-learn are the versions that must match.

> `imbalanced-learn` must be installed on EC2 because the saved pipeline contains the SMOTE step. SMOTE does **nothing** at prediction time — it only runs during training — so API inputs are never resampled.

Quick check that the model loads:
```bash
python -c "import joblib; m=joblib.load('churn_model.pkl'); print('Model OK')"
```

---

## PART E — Run the API

### Option 1 — quick test (stops when you close the terminal)
```bash
gunicorn --workers 2 --bind 0.0.0.0:5000 app:app
```
Open `http://EC2_IP:5000` in your browser. Press `Ctrl+C` to stop.

### Option 2 — run permanently as a service (recommended for the demo)
```bash
sudo cp churn-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now churn-api
sudo systemctl status churn-api        # should show "active (running)" — press q to exit
```
Useful commands:
```bash
sudo journalctl -u churn-api -f        # live logs (each prediction is logged)
sudo systemctl restart churn-api       # after changing files
```

---

## PART F — End-to-end testing (screenshot each one)

**1. Browser** → `http://EC2_IP:5000` → click "Load high-risk example" → **Predict churn**, then "Load low-risk example" → **Predict churn**.

**2. Health check** → `http://EC2_IP:5000/health` and `http://EC2_IP:5000/model-info`

**3. curl from the EC2 terminal or your laptop:**
```bash
curl -X POST http://EC2_IP:5000/predict \
  -H "Content-Type: application/json" \
  -d '{"Tenure Months":2,"Monthly Charges":95.5,"Total Charges":191,"Senior Citizen":"Yes","Partner":"No","Dependents":"No","Multiple Lines":"Yes","Internet Service":"Fiber optic","Online Security":"No","Online Backup":"No","Device Protection":"No","Tech Support":"No","Streaming TV":"Yes","Streaming Movies":"Yes","Contract":"Month-to-month","Paperless Billing":"Yes","Payment Method":"Electronic check"}'
```
Expected: `"prediction": "Churn"`, probability ≈ 0.94, `"risk_level": "High"`.

*(Windows PowerShell: use `curl.exe` instead of `curl` and put the command on one line.)*

**4. Error handling:**
```bash
curl -X POST http://EC2_IP:5000/predict -H "Content-Type: application/json" -d '{"Tenure Months":"abc","Contract":"Ten year"}'
```
Expected: HTTP 400 with a list of what's wrong.

**5. From Colab** → in Step 7 set `EC2_URL = 'http://EC2_IP:5000'` and run the 3 cells (single prediction, error test, batch of 5 real test customers vs actual labels).

**6. Postman (optional):** POST → `http://EC2_IP:5000/predict` → Body → raw → JSON → paste the JSON above.

---

## API reference (for your documentation)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Web form |
| GET | `/health` | Service & model status |
| GET | `/model-info` | Features, allowed values, test metrics |
| POST | `/predict` | Predict for one customer (JSON object) |
| POST | `/predict_batch` | Predict for a list of customers (JSON array) |

Response example:
```json
{"prediction": "Churn", "churn_value": 1, "churn_probability": 0.8878, "risk_level": "High", "input": {...}}
```
Error codes: `400` invalid/missing input · `404` unknown endpoint · `405` wrong method · `500` prediction failure.

---

## Troubleshooting
| Problem | Fix |
|---|---|
| Browser can't reach `EC2_IP:5000` (times out) | Security group needs inbound **Custom TCP 5000 from 0.0.0.0/0**. Use `http://` not `https://`. |
| `ssh: Connection timed out` | SSH rule source must be "My IP" — your IP may have changed; edit the rule. |
| `Permission denied (publickey)` | Username is `ubuntu` for Ubuntu AMIs; check the `.pem` path. |
| `ModuleNotFoundError: imblearn` | `pip install imbalanced-learn==<version from Colab>` inside the venv. |
| `AttributeError` / unpickling error when loading model | scikit-learn on EC2 ≠ Colab version. `pip install scikit-learn==<version from Colab>`. |
| Service won't start | `sudo journalctl -u churn-api -n 50` to see the error. Check the folder is `/home/ubuntu/churn-app`. |
| Out of memory on t2.micro | Change `--workers 2` to `--workers 1` in the service file, then `daemon-reload` + `restart`. |
| Public IP changed | It changes after Stop/Start. Use the new IP (or attach an Elastic IP). |

**After grading:** stop or terminate the instance to avoid charges.

---

## Documentation checklist (maps to the rubric)
**Dataset & Preprocessing (15)** — Steps 1–2: shape/info/describe, missing-value table + chart, the 11 blank `Total Charges` (tenure 0 → filled with 0), duplicate check (0), constant columns, IQR table + boxplots (no outliers), EDA charts, encoding (One-Hot) and scaling (StandardScaler), stratified 80/20 split, **SMOTE class-distribution table + chart (train before/after, test unchanged)**.
**Feature Selection** — Step 3: drop table (IDs, constants, location, leakage: Churn Label / Score / CLTV / Reason), Chi-square table, Mutual Information chart, 17 final features, target = `Churn Value`.
**Models (15)** — Step 4: 7 models trained with SMOTE, metrics table (Precision, Recall, F1, ROC-AUC, 5-fold CV F1), **no-SMOTE vs SMOTE comparison table + Recall/F1 charts**, 7 confusion matrices, why Precision/Recall/F1/ROC-AUC instead of accuracy.
**Meta-Classifier** — Step 5: SMOTE → top-3 base models (by F1) → Logistic Regression meta-model, out-of-fold predictions (cv=5), meta weights, comparison chart vs base models, 2 user-input tests.
**AWS Deployment (10)** — Parts B–E: instance details, security group, `pip install`, `systemctl status` showing active.
**End-to-end testing (10)** — Part F: browser form (Churn + Stay), `/health`, curl, 400 error test, Colab Step 7 outputs, `journalctl` logs.
