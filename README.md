# 🎨🏛️ Harvard's Artifact Collection

This project fetches artifact data from the Harvard Art Museums API,  
stores it in PostgreSQL, and visualizes it with Streamlit.

## 🚀 Features
- API data collection (metadata, media, colors)
- PostgreSQL database storage
- Streamlit dashboard with queries

## 📂 Project Structure
- `notebook/` → Jupyter Notebook for ETL + DB setup
- `streamlit_app/` → Streamlit app
- `requirements.txt` → dependencies

## ▶️ Run the App
```bash
pip install -r requirements.txt
cd streamlit_app
streamlit run app.py
