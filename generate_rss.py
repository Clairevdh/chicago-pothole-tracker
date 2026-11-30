import pandas as pd
import xml.etree.ElementTree as ET
from email.utils import format_datetime
from datetime import timezone

# Read the latest Chicago 311 data.
df = pd.read_csv("backup.csv")

df["created_date"] = pd.to_datetime(
    df["created_date"], errors="coerce"
)

df = df.dropna(subset=["created_date", "sr_number"])

# Include the 50 most recent pothole reports.
df = df.sort_values(
    "created_date", ascending=False
).head(50)

rss = ET.Element("rss", version="2.0")
channel = ET.SubElement(rss, "channel")

ET.SubElement(channel, "title").text = (
    "Chicago Pothole Tracker Updates"
)

ET.SubElement(channel, "link").text = (
    "https://chicago-pothole-tracker.streamlit.app"
)

ET.SubElement(channel, "description").text = (
    "Recent Chicago 311 pothole service requests. "
    "Automatically updated every six hours."
)

ET.SubElement(channel, "language").text = "en-us"

for _, row in df.iterrows():
    item = ET.SubElement(channel, "item")

    address = str(row["street_address"])
    status = str(row["status"])
    report_id = str(row["sr_number"])

    ET.SubElement(item, "title").text = (
        f"Pothole report: {address}"
    )

    ET.SubElement(item, "description").text = (
        f"Status: {status}. Report ID: {report_id}."
    )

    ET.SubElement(item, "link").text = (
        "https://chicago-pothole-tracker.streamlit.app"
    )

    ET.SubElement(
        item, "guid", isPermaLink="false"
    ).text = report_id

    date = row["created_date"].to_pydatetime()

    if date.tzinfo is None:
        date = pd.Timestamp(date).tz_localize(
            "America/Chicago",
            ambiguous=False,
            nonexistent="shift_forward"
        ).to_pydatetime()

    ET.SubElement(item, "pubDate").text = (
        format_datetime(date.astimezone(timezone.utc))
    )

tree = ET.ElementTree(rss)

tree.write(
    "rss.xml",
    encoding="utf-8",
    xml_declaration=True
)

print("RSS feed successfully generated.")
