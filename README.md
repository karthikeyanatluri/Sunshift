# SunShift

Solar forecasting, priority load balancing and green-building energy planning for a simulated site (originally PS-CLEAN-04). Suitable for exploring educational, residential, commercial, healthcare, industrial, hospitality, public, transport, agricultural and utility facilities. Historic German national profiles are scaled to the user's site; they are not measured sector-specific demand. No physical switching hardware or live equipment control. All operational settings start empty.

Choose an example sector in Setup > Building setup > Records to create optional, labelled structure examples. Examples contain no equipment, measured values or floor areas. A configured site may mix building types; energy calculations cover the entire site. The building filter scopes monitoring only. Existing API fields, settings filenames and dispatch formulas are retained for compatibility.

## Run

Python 3.11+ and Node.js are required. Install backend/requirements.txt and run npm install in frontend. For this machine the .runtime Python environment and the downloaded OPSD data are available. Run the following from the project directory:

```powershell
.runtime\Scripts\python.exe -m backend.train
.runtime\Scripts\python.exe -m backend.profile_training
.runtime\Scripts\python.exe -m pytest backend/tests -q
npm --prefix frontend run build
.\start-sunshift.cmd
```

For LAN access, use start-sunshift-lan.cmd on a trusted network. The launchers serve the compiled frontend through the current FastAPI backend. Port 8000 is preferred; if occupied, the launcher reserves the next available port through 8010 and opens the actual URL. The port is printed in the launcher window. Do not reuse an old URL when the port changes. GET /api/health identifies the current API.

## Data and model

Place OPSD Time series 2020-10-06 time_series_60min_singleindex.csv and Weather data 2020-09-16 weather_data.csv in backend/data. No synthetic production data. German national values are in MW; the campus is scaled using user-entered capacity and the observed pre-2019 maximum. Negative temperature values are valid; invalid negative power and radiation are missing. Missing targets are never filled. Training 2015–2018, evaluation 2019; recorded weather rather than operational weather forecasts. Daylight quantile calibration shifts observations by 24 hours. Train national quantile model before running; the current model is quantiles-national.joblib. Training-only profile suggestions use expanding 2017 and 2018 validation folds. They are not automatically applied.

## Setup and planning

Setup saves a validated JSON file in backend/data/campus_settings.json. No campus defaults. Forecast works without settings, in MW. The planner scales to campus kW, uses planned demand and P50 for day-ahead job proposals, and separates critical, essential and flexible loads. Source allocation is simulated accounting. Physical separation of supply would need separate circuits and switching hardware. Job decisions and replay progress are persisted locally and reset for a changed settings revision. The rules use hourly intervals and Berlin clock times within a 24-hour UTC day. A job whose usual local block does not occur within the selected UTC day is rejected with an explanation.

The rule-based planner is not an optimal optimizer. It prioritizes critical, then essential, then flexible loads; it preserves seasonal emergency reserve except for critical deficits. The job proposal tests allowed starts using P50 and planned demand, minimizing estimated coal and grid energy for each job. Sequential scheduling is not a globally optimal fuel-minimization algorithm. Accepted jobs may be deferred before they begin if a flexible shortage appears, within the deadline, using only current observations. Rejected jobs retain the usual time. Actual job completion is checked using served energy; a scheduled deadline is not a guarantee of completion.

Sandbox keeps original coal schedule fixed, applies user cloud loss, demand changes and coal/grid failure from the selected start hour, and compares with the unmodified dispatch. Failure persists to the end of the simulated horizon. Reserve and storage advice is illustrative; no cost, accuracy or savings are invented. Historical results are not live forecasts.



## Problem statement (PS-CLEAN-04)

Develop a forecasting system that estimates short-term solar or wind energy generation using historical output and relevant weather observations. The system should quantify forecast uncertainty, compare predicted and actual production, and provide summaries that support energy scheduling and storage decisions. It should handle missing data and changing weather conditions, and offer clear visualisations for operators. The objective is to improve renewable-energy planning and reduce avoidable mismatches between expected generation and electricity demand.

## Optional building intelligence

Building records and user readings are saved locally in backend/data/building_data.json. The forecast is independent of building records; the plan can reprioritize existing linked pumping jobs when eligible safety readings are available. No equipment demand is added twice. For a building equipment setup, register a building, floor/zone and equipment; explicitly enter its demand class and protection flag. Configure limits, stale time and linked flexible job names for pumps or HVAC scheduling. Import CSV with the exact columns timestamp,building,floor,zone,equipment,measure,value,unit. Timestamp must include a timezone. Units: power kW, temperature C, humidity %, occupancy count, daylight lux, tank_level L, co2 ppm, flow L/min. Invalid rows are returned with row numbers and reasons. No missing reading becomes zero.

Building checks reconcile hourly recorded equipment power against the corresponding campus plan day. A reading is not added to campus demand. Scenario outputs are labelled simulated; equipment-only scenarios do not predict entire-campus impact. Pump and pre-cooling scheduling uses the original job scheduler, and a low-water scenario reclassifies the linked job as essential in the simulated dispatch. No live devices are controlled. For the legal pages, provide team name, contact addresses and effective date in Setup. Public release is blocked until all are provided. Check release readiness with:

```powershell
.runtime\Scripts\python.exe -m backend.release_check
```

Restart the FastAPI server after backend changes. The local prototype does not require legal metadata to run, and should not be exposed to untrusted networks since it has no authentication.


## Audit corrections and simulation modes

The scheduler ranks candidate schedules by unserved critical, essential and flexible energy (in that order), then emergency reserve shortfall, backup energy and solar curtailment. This is a forecast-based sequential heuristic, not a globally optimal scheduler or guarantee of actual delivery. No forecast model or training datasets were changed.

Classify existing flexible jobs in Setup before linking a water pump, pre-cooling or EV charging scenario. Existing unclassified jobs still work in the original planner. Historical replay uses UTC dates and explicit UTC start hours in both sandboxes, so daylight-saving changes are not silently resolved. Berlin local job windows remain unchanged; ambiguous usual job times are rejected unless an explicit UTC simulation start is supplied.

Building monitoring displays latest user readings separately from historical campus replay. Campus-wide equipment simulations require a UTC start, duration and matching power readings or explicit user-supplied hypothetical baseline power. For each selected interval, the dispatch replaces the existing equipment subset by the simulated amount, checks the relevant class budget, and uses the original source-priority and battery accounting rules. Linked jobs use the existing scheduler and measured/scheduled baseline must agree. Occupancy and daylight changes require a user-specified power impact; no unsupported energy savings are inferred. Sensor loss alone changes availability of measurements, not equipment consumption. Approval is revalidated before replay. Emergency pumping is reclassified as essential and its tank projection is unavailable if full requested pump energy is not served. No field value or legal effective date is fabricated.


Buildings may be labelled with an optional campus building type from the catalogue provided by GET /api/building/settings. The category is metadata only and does not assign loads, create equipment, populate values or change dispatch. Older records without a category remain accepted.

## Building drawing import
Building setup > Drawing accepts PDF or SVG text labels and PNG/JPG/WebP previews with optional local OCR. PDF extraction uses the optional locally installed PyMuPDF package (current Python or this project's `.venv`), a time-limited subprocess and no third-party service. PyMuPDF is separately licensed; consult its licence before distribution. The 10 MB limit applies to uploads; PDF extraction is limited to 30 pages and 300 short labels. Scanned PDFs and raster images can use a locally installed Tesseract executable (PATH or the Windows Program Files Tesseract-OCR directory). OCR is limited to two scanned PDF pages per request and the existing time and size limits. If the engine is missing or labels cannot be read, use manual entry. Outlined SVG text still requires manual entry. OCR labels are not verified. Drawings are not retained. Choose a building and floor, select or type verified zone labels, review and save. No floor area, equipment rating, occupancy, or electricity usage is inferred.


## Local prototype hardening

- Network connections can view records and run unsaved simulations; edit via the server computer's loopback URL. This is not authentication or confidentiality. Do not expose the server publicly.
- Browser settings saves include a revision token; stale saves receive HTTP 409. Legacy local API clients without a revision remain supported and should supply If-Match to avoid lost updates.
- The server stores the greatest reported replay hour per UTC date and scheduling decisions in campus_settings_replay.json. A changed site configuration starts a new replay state. Keep one server process; do not run multiple writers. Replay progress is historical simulation state, not a real-time clock.
- CSV imports are limited to 2 MiB and 10,000 records per request, with 100,000 retained readings. The request body limit is 16 MiB. These are technical resource limits, not assumed equipment data. Export records before clearing them.
- The ordinary historical simulation reprioritizes a linked flexible pumping job using fresh observed tank levels at each interval if all limits, flow and matching rated power are configured. It never adds a second job. If no eligible job remains or water data is insufficient, no new pumping energy is invented. Safety constraints and future comfort remain unverified in this prototype.
- Optional OCR requires a separate local Tesseract executable; no cloud calls or automatic geometry inference. Restart the server after updating the code.
# Date modes

Choose the data mode in the header. Historical 2019 uses the original
recorded-weather evaluation and dispatch. Future simulation (2020–2099)
maps the same UTC month/day and hour from 2019 to the selected date
(February 29 uses February 28); its reference measurements are not actual
observations for the simulated date. Calendar labels use Berlin local time.

Imported data mode requires saved site settings and an eight-day hourly CSV
in Setup. Download the blank template, fill the previous seven days of
observed solar kW, target-day planned demand kW, and available target-day
weather forecasts issued by the start of the target UTC day. Optional
actual target-day measurements must be completed observations. Missing
weather invokes the original no-weather model; unknown actuals stay blank.
Predictions use the existing model, not a model trained on 2026 data.
Imported quantiles are not locally calibrated. The energy plan and sandbox
use predicted solar and planned demand, never the target-day actuals.
Only the Forecast screen can evaluate those actuals.

Inputs are stored locally in `backend/data/current_days.json`. Setup can
export, replace or delete each date. Network viewers remain read-only.
Replay decisions are isolated by mode and imported input revision.
Building monitoring continues independently; historical readback
reconciliation remains historical-only. Imported mode can recommend linked jobs
using pre-day safety readings; future simulations do not mix actual building
readings with historical reference demand. New-mode building sandbox calculations are simulations.

## MVP judge demonstration

1. Open the guided tour, then Forecast in historical mode. Explain the 2015-2018
   training period and held-out 2019 evaluation. Show the paired benchmark:
   weather and solar history, history only, and yesterday's output, all on
   exactly the same valid daylight hours. The evaluation uses recorded weather,
   not archived operational weather forecasts.
2. Select a configured site and a 2026 future-simulation date. Explain that
   this remaps the same 2019 UTC reference day; it does not create 2026 observations.
3. In Energy plan, show the critical/essential/flexible allocation and the
   job and reserve constraints. Demonstrate a user-configured flexible job if
   one exists. Do not invent equipment or claim that scheduling is optimal.
4. In Sandbox, run a cloud or supply-failure scenario, compare original and
   simulated outcomes, and point out unserved energy and reserve alerts.
5. In Daily summary, show the with/without-battery impact comparison. Include
   both improvements and deteriorations; confirm demand is comparable and
   remember that start/end battery state and job timing can differ. Export CSV.
6. Show Buildings and Setup's imported-data template. If real site readings
   are unavailable, say so; do not present example layouts as measured data.

The MVP demonstrates an offline, decision-support workflow, not a certified
control system. A site pilot would require consented measured generation and
load, a timestamped day-ahead weather provider or archived forecasts, local
timezone/site calibration, independent validation against observed outcomes,
and operator review of data quality and safety limits. Cost and carbon savings
require independently sourced tariffs and emissions factors plus a comparable
energy accounting horizon; the MVP does not estimate them. Site access
controls and a legal effective date are prerequisites for wider deployment.

## Public read-only demonstration

The root `Dockerfile` builds React and serves the production assets and FastAPI
on one origin. `render.yaml` declares a free Docker web service on Render.
Import the GitHub repository as a Render Blueprint, choose the free plan, and
set `SUNSHIFT_CONTACT_EMAIL` to the approved team contact addresses in Render.
The approved legal effective date is 2026-12-23. The container refuses to start
without valid legal metadata or if its initial files would overwrite other data.

The demo uses the explicitly illustrative assumptions in `deployment/demo_site.json`,
not private site settings or real building equipment readings. It includes the
existing trained national model and fetches only the required columns of the
original OPSD releases at image build time. Historical replay and hypothetical
future simulations are available; imported current readings require the local
version. Server-side access guards block shared data changes and uploads, while
allowing non-persistent scenario calculations. No real equipment is controlled.

To publish the source from the original Windows project, run
`powershell -NoProfile -File .\publish-source.ps1` after authenticating to GitHub.
The script clones the existing repository, stages an explicit source allowlist,
and asks for confirmation before pushing. Local settings, raw datasets, private
readings and virtual environments are not copied.

Render free hosting may sleep when idle and has limited memory and CPU. Container
build, health checks, cold starts and forecast performance must be verified on
the deployed service; the Docker configuration does not by itself prove readiness.

