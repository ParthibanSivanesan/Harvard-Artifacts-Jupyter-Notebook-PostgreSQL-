import streamlit as st
import psycopg2
import pandas as pd
import requests
import time
from insert_helpers import insert_metadata, insert_media, insert_colors

# ---------- Global state ----------
if "metadata" not in st.session_state:
    st.session_state.metadata = []
if "media" not in st.session_state:
    st.session_state.media = []
if "colors" not in st.session_state:
    st.session_state.colors = []
if "conn" not in st.session_state:
    st.session_state.conn = None

# ---------- Queries ----------
QUERIES = {
    #--------🏺 artifact_metadata Table
    #List all artifacts from the 11th century belonging to Byzantine culture.
    "Q1: 11th century Byzantine": """
        SELECT * FROM artifact_metadata
        WHERE century ILIKE '%11%' AND culture ILIKE '%byzantine%';
    """,
    #What are the unique cultures represented in the artifacts?
    "Q2: Unique cultures": "SELECT DISTINCT culture FROM artifact_metadata WHERE culture IS NOT NULL;",
    #List all artifacts from the Archaic Period.
    "Q3: Archaic period": "SELECT * FROM artifact_metadata WHERE period ILIKE '%archaic%';",
    #List artifact titles ordered by accession year in descending order.
    "Q4: Titles ordered by accession year desc": """
        SELECT title, accessionyear FROM artifact_metadata ORDER BY accessionyear DESC NULLS LAST;
    """,
    #How many artifacts are there per department?
    "Q5: Artifacts per department": """
        SELECT department, COUNT(*) AS artifact_count
        FROM artifact_metadata
        GROUP BY department
        ORDER BY artifact_count DESC;
    """,
    #--------🖼️ artifact_media Table
    #Which artifacts have more than 1 image?
    "Q6: Artifacts with >1 image": """
        SELECT m.objectid, md.title, m.imagecount
        FROM artifact_media m JOIN artifact_metadata md ON m.objectid = md.id
        WHERE m.imagecount > 1;
    """,
    #What is the average rank of all artifacts?
    "Q7: Average rank of artifacts": "SELECT AVG(rank) AS avg_rank FROM artifact_media;",
    #Which artifacts have a higher colorcount than mediacount?
    "Q8: Artifacts where colorcount > mediacount": """
        SELECT m.objectid, md.title, m.colorcount, m.mediacount
        FROM artifact_media m JOIN artifact_metadata md ON m.objectid = md.id
        WHERE m.colorcount > m.mediacount;
    """,
    #List all artifacts created between 1500 and 1600.
    "Q9: Artifacts created between 1500 and 1600": """
        SELECT m.objectid, md.title, m.datebegin, m.dateend
        FROM artifact_media m JOIN artifact_metadata md ON m.objectid = md.id
        WHERE (m.datebegin BETWEEN 1500 AND 1600) OR (m.dateend BETWEEN 1500 AND 1600);
    """,
    #How many artifacts have no media files?
    "Q10: Count artifacts with no media": """
        SELECT COUNT(*) AS no_media_count
        FROM artifact_media
        WHERE (imagecount IS NULL OR imagecount = 0) AND (mediacount IS NULL OR mediacount = 0);
    """,
    #-------------🎨 artifact_colors Table
    #What are all the distinct hues used in the dataset?
    "Q11: Distinct hues": "SELECT DISTINCT hue FROM artifact_colors WHERE hue IS NOT NULL;",
    #What are the top 5 most used colors by frequency?  
    "Q12: Top 5 most used colors": """
        SELECT color, COUNT(*) AS freq
        FROM artifact_colors
        GROUP BY color
        ORDER BY freq DESC
        LIMIT 5;
    """,
    #What is the average coverage percentage for each hue?
    "Q13: Average percent per hue": """
        SELECT hue, AVG(percent) AS avg_percent FROM artifact_colors GROUP BY hue;
    """,
    #List all colors used for a given artifact ID.
    "Q14: Colors for specific artifact (Example: first ID)": """
        SELECT color, hue, percent, css3
        FROM artifact_colors
        WHERE objectid = (SELECT id FROM artifact_metadata LIMIT 1);
    """,
    #What is the total number of color entries in the dataset?
    "Q15: Total number of color entries": "SELECT COUNT(*) FROM artifact_colors;",
    #------------🔗 Join-Based Queries
    #List artifact titles and hues for all artifacts belonging to the Byzantine culture.
    "Q16: Titles and hues for Byzantine culture": """
        SELECT md.title, c.hue
        FROM artifact_metadata md JOIN artifact_colors c ON md.id = c.objectid
        WHERE md.culture ILIKE '%byzantine%';
    """,
    #List each artifact title with its associated hues.
    "Q17: Each artifact title with hues": """
        SELECT md.title, STRING_AGG(DISTINCT c.hue, ', ') AS hues
        FROM artifact_metadata md JOIN artifact_colors c ON md.id = c.objectid
        GROUP BY md.title;
    """,
    #Get artifact titles, cultures, and media ranks where the period is not null.
    "Q18: Titles, cultures, ranks (period not null)": """
        SELECT md.title, md.culture, m.rank
        FROM artifact_metadata md JOIN artifact_media m ON md.id = m.objectid
        WHERE md.period IS NOT NULL;
    """,
    #Find artifact titles ranked in the top 10 that include the color hue "Grey".
    "Q19: Top 10 ranked titles with hue Grey": """
        SELECT DISTINCT md.title
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        JOIN artifact_colors c ON md.id = c.objectid
        WHERE m.rank <= 10 AND c.hue ILIKE '%grey%';
    """,
    #How many artifacts exist per classification, and what is the average media count for each?
    "Q20: Artifacts per classification & avg mediacount": """
        SELECT md.classification, COUNT(*) AS artifact_count, AVG(m.mediacount) AS avg_mediacount
        FROM artifact_metadata md LEFT JOIN artifact_media m ON md.id = m.objectid
        GROUP BY md.classification
        ORDER BY artifact_count DESC;
    """,

    # Additional Queries
    "A1: Top 10 classifications by artifact count": """
        SELECT classification, COUNT(*) AS cnt
        FROM artifact_metadata
        GROUP BY classification
        ORDER BY cnt DESC
        LIMIT 10;
    """,
    "A2: Top 10 cultures by avg accession year": """
        SELECT culture, AVG(accessionyear) AS avg_year
        FROM artifact_metadata
        WHERE accessionyear IS NOT NULL
        GROUP BY culture
        ORDER BY avg_year DESC
        LIMIT 10;
    """,
    "A3: Artifacts with longest descriptions": """
        SELECT id, title, LENGTH(COALESCE(description,'')) AS desc_len
        FROM artifact_metadata
        ORDER BY desc_len DESC
        LIMIT 10;
    """,
    "A4: Hue counts per classification": """
        SELECT md.classification, c.hue, COUNT(*) AS hue_count
        FROM artifact_metadata md JOIN artifact_colors c ON md.id = c.objectid
        GROUP BY md.classification, c.hue
        ORDER BY md.classification, hue_count DESC;
    """,
    "A5: Artifacts with zero images but with colors": """
        SELECT md.id, md.title
        FROM artifact_metadata md
        JOIN artifact_media m ON md.id = m.objectid
        JOIN artifact_colors c ON md.id = c.objectid
        WHERE (m.imagecount IS NULL OR m.imagecount = 0)
        GROUP BY md.id, md.title;
    """,
    "A6: Avg color percent per classification": """
        SELECT md.classification, AVG(c.percent) AS avg_pct
        FROM artifact_metadata md JOIN artifact_colors c ON md.id = c.objectid
        GROUP BY md.classification
        ORDER BY avg_pct DESC;
    """,
    "A7: Artifact count per century": """
        SELECT century, COUNT(*) AS cnt
        FROM artifact_metadata
        GROUP BY century
        ORDER BY cnt DESC;
    """,
    "A8: Titles containing 'portrait'": """
        SELECT id, title FROM artifact_metadata WHERE title ILIKE '%portrait%';
    """,
    "A9: Departments with highest avg mediacount": """
        SELECT md.department, AVG(m.mediacount) AS avg_media
        FROM artifact_metadata md JOIN artifact_media m ON md.id = m.objectid
        GROUP BY md.department
        ORDER BY avg_media DESC
        LIMIT 10;
    """,
    "A10: Top 20 colors by avg percent": """
        SELECT color, AVG(percent) AS avg_percent
        FROM artifact_colors
        GROUP BY color
        ORDER BY avg_percent DESC
        LIMIT 20;
    """
}

# ---------- DB Helper ----------
def connect_db(host, port, dbname, user, pwd):
    return psycopg2.connect(host=host, port=port, dbname=dbname, user=user, password=pwd)

def get_table_counts(conn):
    cur = conn.cursor()
    counts = {}
    for table in ["artifact_metadata", "artifact_media", "artifact_colors"]:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        counts[table] = cur.fetchone()[0]
    cur.close()
    return counts

# ---------- API Helpers ----------
API_KEY = "16eb70c9-9b58-4178-94c0-536edcae5c9b"

def get_classification_list():
    url = "https://api.harvardartmuseums.org/classification"
    params = {"apikey": API_KEY, "size": 100}
    r = requests.get(url, params=params)
    data = r.json()
    records = data.get("records", [])
    # only classifications with >=2500 objects
    return [rec["name"] for rec in records if rec.get("objectcount", 0) >= 2500]

def fetch_classification_records(api_key, classification, target=100, size=50):
    url = "https://api.harvardartmuseums.org/object"
    page = 1
    metadata, media, colors = [], [], []
    while len(metadata) < target:
        params = {"apikey": api_key, "classification": classification, "size": size, "page": page}
        r = requests.get(url, params=params)
        if r.status_code != 200: break
        data = r.json()
        for rec in data.get("records", []):
            oid = rec.get("id")
            metadata.append({
                "id": oid, "title": rec.get("title"), "culture": rec.get("culture"),
                "period": rec.get("period"), "century": rec.get("century"),
                "medium": rec.get("medium"), "dimensions": rec.get("dimensions"),
                "description": rec.get("description"), "department": rec.get("department"),
                "classification": rec.get("classification"), "accessionyear": rec.get("accessionyear"),
                "accessionmethod": rec.get("accessionmethod")
            })
            media.append({
                "objectid": oid, "imagecount": rec.get("imagecount"), "mediacount": rec.get("mediacount"),
                "colorcount": rec.get("colorcount"), "rank": rec.get("rank"),
                "datebegin": rec.get("datebegin"), "dateend": rec.get("dateend")
            })
            for c in rec.get("colors") or []:
                colors.append({
                    "objectid": oid, "color": c.get("color"), "spectrum": c.get("spectrum"),
                    "hue": c.get("hue"), "percent": c.get("percent"), "css3": c.get("css3")
                })
        if page >= data["info"]["pages"]: break
        page += 1
        time.sleep(0.1)
    return metadata, media, colors

# ---------- Page Layout ----------
st.set_page_config(page_title="Harvard Artifacts Explorer", layout="wide")
st.markdown("<h1 style='text-align: center;'>🎨🏛️ Harvard's Artifact Collection</h1>", unsafe_allow_html=True)

# Sidebar: Postgres connection
st.sidebar.header("Postgres Connection")
host = st.sidebar.text_input("Host", "localhost")
port = st.sidebar.text_input("Port", "5432")
dbname = st.sidebar.text_input("Database", "harvard_db")
user = st.sidebar.text_input("User", "postgres")
pwd = st.sidebar.text_input("Password", type="password")

if st.sidebar.button("Connect"):
    try:
        st.session_state.conn = connect_db(host, port, dbname, user, pwd)
        st.sidebar.success("Connected to PostgreSQL ✅")
    except Exception as e:
        st.sidebar.error(f"Failed to connect: {e}")

if st.sidebar.button("Disconnect"):
    if st.session_state.conn:
        st.session_state.conn.close()
        st.session_state.conn = None
        st.sidebar.success("Disconnected")

# ---------- Classification Dropdown ----------
classification_list = get_classification_list()
classification = st.selectbox("Choose Classification", [""] + classification_list)

if st.button("Collect Data"):
    if not classification:
        st.error("Select a classification")
    else:
        md, med, cols = fetch_classification_records(API_KEY, classification, target=50)
        st.session_state.metadata, st.session_state.media, st.session_state.colors = md, med, cols
        st.success(f"Collected {len(md)} metadata, {len(med)} media, {len(cols)} colors.")

# ---------- Main Buttons ----------
col1, col2, col3 = st.columns(3)

with col1:
    if st.button("Load Data from API"):
        st.subheader("Metadata")
        st.json(st.session_state.metadata, expanded=False)
        st.subheader("Media")
        st.json(st.session_state.media, expanded=False)
        st.subheader("Colors")
        st.json(st.session_state.colors, expanded=False)

with col2:
    if st.button("Insert Data to SQL"):
        if st.session_state.conn is None:
            st.error("Connect to DB first")
        else:
            cur = st.session_state.conn.cursor()
            try:
                insert_metadata(cur, st.session_state.metadata)
                insert_media(cur, st.session_state.media)
                insert_colors(cur, st.session_state.colors)
                st.session_state.conn.commit()

                st.success("Data inserted into DB successfully ✅")

                # Show table counts
                counts = get_table_counts(st.session_state.conn)
                st.info(
                    f"📊 Table Status → "
                    f"Metadata: {counts['artifact_metadata']} | "
                    f"Media: {counts['artifact_media']} | "
                    f"Colors: {counts['artifact_colors']}"
                )

                # ✅ Show preview of inserted data
                if st.session_state.metadata:
                    st.subheader("Metadata Preview")
                    st.dataframe(pd.DataFrame(st.session_state.metadata))

                if st.session_state.media:
                    st.subheader("Media Preview")
                    st.dataframe(pd.DataFrame(st.session_state.media))

                if st.session_state.colors:
                    st.subheader("Colors Preview")
                    st.dataframe(pd.DataFrame(st.session_state.colors))

            except Exception as e:
                st.error(f"Insert failed: {e}")
                st.session_state.conn.rollback()


with col3:
    if st.button("Display Data from SQL Queries"):
        st.session_state.show_queries = True

# ---------- Query Section ----------
if st.session_state.get("show_queries", False):
    qname = st.selectbox("Choose query", list(QUERIES.keys()))
    run_q = st.button("Run Query")
    if run_q:
        if st.session_state.conn is None:
            st.error("Connect to DB first")
        else:
            cur = st.session_state.conn.cursor()
            cur.execute(QUERIES[qname])
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
            df = pd.DataFrame(rows, columns=cols)
            st.dataframe(df)