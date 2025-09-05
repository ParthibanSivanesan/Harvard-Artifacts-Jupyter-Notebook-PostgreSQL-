
from typing import List, Dict, Any

def insert_metadata(cursor, metadata: List[Dict[str, Any]]):
    sql = """
    INSERT INTO artifact_metadata
    (id, title, culture, period, century, medium, dimensions, description, department, classification, accessionyear, accessionmethod)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT (id) DO NOTHING
    """
    for item in metadata:
        cursor.execute(sql, (
            item.get("id"), item.get("title"), item.get("culture"), item.get("period"),
            item.get("century"), item.get("medium"), item.get("dimensions"), item.get("description"),
            item.get("department"), item.get("classification"), item.get("accessionyear"), item.get("accessionmethod")
        ))

def insert_media(cursor, media: List[Dict[str, Any]]):
    sql = """
    INSERT INTO artifact_media
    (objectid, imagecount, mediacount, colorcount, rank, datebegin, dateend)
    VALUES (%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT (objectid) DO NOTHING
    """
    for item in media:
        cursor.execute(sql, (
            item.get("objectid"), item.get("imagecount"), item.get("mediacount"),
            item.get("colorcount"), item.get("rank"), item.get("datebegin"), item.get("dateend")
        ))

def insert_colors(cursor, colors: List[Dict[str, Any]]):
    sql = """
    INSERT INTO artifact_colors
    (objectid, color, spectrum, hue, percent, css3)
    VALUES (%s,%s,%s,%s,%s,%s)
    """
    for item in colors:
        cursor.execute(sql, (
            item.get("objectid"), item.get("color"), item.get("spectrum"),
            item.get("hue"), item.get("percent"), item.get("css3")
        ))
