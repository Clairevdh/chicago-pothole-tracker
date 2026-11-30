# Chicago Pothole Tracker
Melany Ruiz & Claire van den Herik

## Problem and audience
Chicago residents, drivers and cyclists need a convenient way to locate reported potholes, check request status and understand neighborhood differences in closure time. The app combines a searchable map, report details, community voting and evidence-based statistics.

## Run
In Terminal, open this folder and run:
```
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```
Open http://localhost:8501. For public hosting, upload app.py and requirements.txt to GitHub and deploy through https://share.streamlit.io. Test the public link in a private browser window before submitting.

## Data and method
Source: City of Chicago 311 Service Requests, https://data.cityofchicago.org/d/v6vf-nfxy. The app retrieves 2026 pothole-related requests through the Socrata API in pages of 10,000 and caches results for one hour. Refreshing or interacting after expiration can trigger a new retrieval; there is no independent scheduled background job. Each row is a request, not necessarily a unique pothole. The code removes missing and duplicate IDs, parses dates and coordinates, preserves unknown categories, and excludes missing or negative closure intervals. It compares report volume, median closure time (minimum 20 valid closed requests per area) and monthly volume. The current month is incomplete. Maps display at most 2,000 matching points. Closure is not proof of repair. Reporting differences, population and road mileage prevent causal conclusions about fairness.

## Voting and privacy
SQLite stores aggregate votes by public request ID, not names or emails. Session state limits repeat votes within a browser session, not across sessions. Cloud storage may reset. Votes do not notify the city. Do not enter personal information. The app uses external map tiles and city data services.

## AI usage disclosure (review and personalize before submitting)
We used ChatGPT to generate and revise the Python/Streamlit application, troubleshoot installation and map errors, improve data cleaning and analysis, and draft documentation. Team members must verify the results, test the app and accurately describe their own contributions. Add any other AI use before submission.

## Verification
The revised Python file passed a syntax check. Live API, browser interactions, deployment and updated charts still need to be tested on the team's computer. Do not claim unverified extra credit.
## App Screenshots

### Home Dashboard
View Chicago pothole reports and key statistics at a glance.

![Home Dashboard](home%20page.%20png%20.png)

### Interactive Map
Explore reported potholes and filter by location and status.

![Interactive Map](map%20page.%20png%20.png)

### Report Details and Community Voting
Search individual pothole reports and show community support.

![Report Details](reports%20page.%20png.png)

### Data Analysis and Statistics
Compare neighborhood report counts, closure times, and monthly trends.

![Statistics](statistics%20page.%20png.png)
