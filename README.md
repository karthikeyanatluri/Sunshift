#  SunShift
### Intelligent Solar Forecasting, Priority Load Balancing & Green-Building Energy Planning

**Stage 3 – Time-Loop MVP Review | 23 December 2026**

**Team Members**
- Jahnavi Kagitha
- Atluri Karthikeyan Chowdary
- Bhavya Bejawada

---

## 1. Project Overview

SunShift is an intelligent renewable-energy and green-building decision-support platform that combines solar power forecasting, uncertainty estimation, priority-based energy planning, battery management simulations and building-level energy monitoring.

The platform helps operators understand expected solar generation, anticipate potential energy shortages and explore how available energy can be allocated across different load priorities.

SunShift is designed for educational, residential, commercial, healthcare, industrial, hospitality, public, transport, agricultural and utility facilities.

It uses historical German national electricity and weather profiles from Open Power System Data (OPSD), scaled to user-configured site capacity. These profiles are not measured sector-specific or campus-specific demand.

**Project Positioning:**

> SunShift forecasts solar generation, communicates forecast uncertainty and helps operators explore smarter energy allocation and storage decisions.

---

## 2. Problem Statement – PS-CLEAN-04

Develop a forecasting system that estimates short-term solar or wind energy generation using historical output and relevant weather observations. The system should quantify forecast uncertainty, compare predicted and actual production, and provide summaries that support energy scheduling and storage decisions. It should handle missing data and changing weather conditions, and offer clear visualisations for operators. The objective is to improve renewable-energy planning and reduce avoidable mismatches between expected generation and electricity demand.

---

## 3. Objectives

- Forecast short-term solar power generation.
- Quantify uncertainty using P10, P50 and P90 predictions.
- Compare predicted and actual historical production.
- Handle missing weather observations through a history-only forecasting fallback.
- Support critical, essential and flexible load prioritisation.
- Simulate battery charging, discharging and backup supply.
- Explore cloud cover, grid failure and backup supply scenarios.
- Monitor optional building, floor, zone and equipment records.
- Provide energy summaries, alerts and downloadable reports.
- Support future integration with real building energy systems.

---

## 4. Key Features

### 4.1 Solar Forecasting

SunShift uses historical solar generation and weather observations to estimate solar output.

Forecast outputs include:

- **P10:** Lower forecast quantile.
- **P50:** Median forecast.
- **P90:** Upper forecast quantile.

The forecasting workflow includes:

- Historical solar generation.
- Temperature and solar radiation observations.
- Hourly, daily and weekly lag features.
- Missing-weather fallback using historical generation.
- Quantile-based uncertainty estimation.
- Historical forecast-versus-actual comparisons.

The model is trained using 2015–2018 data and evaluated against held-out 2019 data.

The historical evaluation uses recorded weather observations, not archived operational weather forecasts.

### 4.2 Priority-Based Load Balancing

SunShift separates site demand into three configurable categories:

| Load category | Description |
|---|---|
| Critical | Medical facilities, servers, safety and emergency lighting |
| Essential | Classrooms, laboratories and normal lighting |
| Flexible | Water pumping, EV charging and pre-cooling |

The load shares are entered by the user and must total 100%.

The planner prioritises critical loads, followed by essential and flexible loads.

Flexible jobs can be proposed for alternative operating times, subject to their configured power, duration, availability window and deadline.

### 4.3 Battery and Backup Simulation

The energy planning module considers:

- Battery capacity.
- Charging and discharging power limits.
- Minimum and maximum state of charge.
- Charging and discharging efficiency.
- Emergency battery reserve.
- Backup generation limits.
- Backup ramp-up and ramp-down constraints.
- Grid availability and import limits.

The energy accounting model is:

`Solar + Battery Discharge + Coal + Grid Import = Demand + Battery Charge + Export + Losses`

The planner prevents simultaneous battery charging and discharging.

### 4.4 Energy Sandbox

The sandbox allows users to explore hypothetical energy conditions without affecting real equipment.

Supported scenarios include:

- Sudden cloud cover.
- Solar generation reduction.
- Increased energy demand.
- Low battery reserve.
- Coal supply failure.
- Grid supply failure.

It compares the original dispatch with the simulated scenario and displays energy shortages, reserve conditions and relevant alerts.

### 4.5 Green-Building Intelligence

The optional building intelligence module supports:

- Building registration.
- Floor and zone organisation.
- Equipment records.
- Temperature monitoring.
- Humidity monitoring.
- Occupancy readings.
- Daylight measurements.
- Water tank levels.
- Carbon dioxide readings.
- Flow measurements.
- Equipment power monitoring.

Building records can be imported using CSV files.

The platform supports HVAC, water pumping and pre-cooling scenario exploration through existing linked flexible jobs.

Building categories are metadata only. They do not automatically generate equipment, electricity demand, floor areas or measured readings.

### 4.6 Building Drawing Import

The building setup module supports:

- PDF and SVG text-label extraction.
- PNG, JPG and WebP previews.
- Optional local OCR using Tesseract.
- Optional PDF extraction using PyMuPDF.
- Manual verification of extracted building and zone labels.

Drawings are not retained, and the application does not infer floor areas, equipment ratings or energy consumption from drawings.

### 4.7 Daily Summary and Reporting

SunShift provides historical and simulated energy summaries, including:

- Solar generation.
- Battery contribution.
- Backup supply.
- Grid imports.
- Demand allocation.
- Energy shortages.
- Battery reserve conditions.
- With-battery and without-battery comparisons.
- CSV report export.

---

## 5. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Data processing | Pandas, NumPy |
| Forecasting | LightGBM Quantile Regression |
| Backend | FastAPI |
| Frontend | React |
| Frontend build | Node.js and npm |
| Data validation | Pydantic |
| Model storage | Joblib |
| Testing | Pytest |
| Historical data | Open Power System Data |
| Weather data | Historical OPSD weather observations |
| Deployment | Docker and Render |

---

## 6. System Architecture

```text
                 USER
                  |
                  v
          SUNSHIFT FRONTEND
              (React)
                  |
                  v
           FASTAPI BACKEND
                  |
        +---------+----------+
        |         |          |
        v         v          v
    FORECAST   ENERGY PLAN  BUILDING
     ENGINE     ENGINE     INTELLIGENCE
        |         |          |
        v         v          v
    LIGHTGBM   DISPATCH    USER READINGS
     MODEL     SIMULATOR    AND RECORDS
        |         |          |
        +---------+----------+
                  |
                  v
          ENERGY ANALYTICS
                  |
                  v
       DASHBOARDS / ALERTS /
          DAILY REPORTS
```

---

## 7. Data Sources and Forecasting Methodology

### Historical Data

SunShift uses the following OPSD datasets:

1. Time series 2020-10-06 – `time_series_60min_singleindex.csv`
2. Weather data 2020-09-16 – `weather_data.csv`

These files must be placed inside:

```text
backend/data/
```

### Model Training

| Stage | Description |
|---|---|
| Training | 2015–2018 |
| Evaluation | 2019 |
| Forecast interval | Hourly |
| Forecast outputs | P10, P50 and P90 |
| Model | LightGBM quantile model |
| Historical fallback | Solar history without weather |

The feature engineering process includes:

- 24-hour lag.
- 48-hour lag.
- 168-hour lag.
- Seven-day rolling average.
- Temperature.
- Direct solar radiation.
- Diffuse solar radiation.
- Hour of day.
- Day of year.

Training-only profile suggestions use expanding validation folds for 2017 and 2018.

### Important Data Considerations

- Historical German national measurements are expressed in MW.
- Campus/site scaling uses user-entered solar capacity and observed pre-2019 maximum.
- Negative temperature readings are valid.
- Invalid negative power and radiation observations are treated as missing.
- Missing target values are never filled.
- Future simulation reuses the corresponding 2019 reference date; it is not actual future production.
- Historical accuracy results do not establish performance on Indian site measurements.

---

## 8. Application Modes

SunShift supports three operating modes.

### Historical 2019

Uses the original recorded-weather evaluation and historical energy dispatch.

### Future Simulation

Supports simulated dates from 2020 to 2099 by mapping the same UTC month, day and hour from the 2019 reference dataset.

February 29 uses February 28 as its reference.

### Imported Data

Allows users to provide an eight-day hourly CSV containing:

- Previous seven days of observed solar generation.
- Target-day planned demand.
- Available target-day weather forecasts issued by the beginning of the target UTC day.
- Optional completed target-day actual measurements.

The existing trained model is used. Imported actual measurements are reserved for forecast evaluation and are not used by the energy planner.

---

## 9. Installation and Setup

### Prerequisites

- Python 3.11 or later.
- Node.js.
- npm.
- Windows PowerShell or a compatible terminal.

### Step 1: Install Backend Dependencies

From the project root:

```powershell
.runtime\Scripts\python.exe -m pip install -r backend/requirements.txt
```

### Step 2: Install Frontend Dependencies

```powershell
npm --prefix frontend install
```

### Step 3: Add Historical Datasets

Place the following files inside `backend/data/`:

```text
time_series_60min_singleindex.csv
weather_data.csv
```

### Step 4: Train the Forecasting Model

```powershell
.runtime\Scripts\python.exe -m backend.train
```

### Step 5: Generate Training Profiles

```powershell
.runtime\Scripts\python.exe -m backend.profile_training
```

### Step 6: Run Backend Tests

```powershell
.runtime\Scripts\python.exe -m pytest backend/tests -q
```

### Step 7: Build Frontend

```powershell
npm --prefix frontend run build
```

### Step 8: Launch SunShift

```powershell
.\start-sunshift.cmd
```

The launcher prefers port 8000 and searches for another available port up to 8010 if necessary.

Use the actual URL printed by the launcher.

### LAN Access

For trusted local networks:

```powershell
.\start-sunshift-lan.cmd
```

LAN access is not authenticated access. Do not expose the application to untrusted networks.

---

## 10. Configuration and User Settings

SunShift does not silently populate campus or equipment settings.

Users configure their site through the Setup section.

Settings include:

- Solar capacity.
- Peak demand.
- Critical, essential and flexible load shares.
- Flexible job schedules.
- Battery capacity and power limits.
- Battery efficiency.
- Emergency battery reserves.
- Coal backup constraints.
- Grid availability and import limits.
- Alert thresholds.
- Sandbox conditions.

Settings are validated and stored locally in:

```text
backend/data/campus_settings.json
```

The planner does not run until all required settings have been provided.

The application distinguishes values as:

- From dataset.
- Entered by user.
- Calculated.
- Simulated.

---

## 11. Building Data Import

Building readings can be imported using a CSV file with the exact columns:

```csv
timestamp,building,floor,zone,equipment,measure,value,unit
```

Supported measurement units include:

| Measurement | Unit |
|---|---|
| Power | kW |
| Temperature | C |
| Humidity | % |
| Occupancy | count |
| Daylight | lux |
| Tank level | L |
| CO2 | ppm |
| Flow | L/min |

Timestamps must include a timezone.

Invalid rows are returned with row numbers and explanations.

Missing readings are not converted to zero.

Building equipment readings are reconciled against campus plans and are not automatically added a second time to site demand.

---

## 12. API Endpoints

The platform includes configuration and monitoring APIs.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Application health |
| `GET /api/settings` | Retrieve site settings |
| `PUT /api/settings` | Update site settings |
| `GET /api/data-profile` | Retrieve training data profile |
| `GET /api/building/settings` | Retrieve building configuration and category catalogue |

Additional forecasting, energy planning, building and simulation endpoints are implemented in the backend.

---

## 13. MVP Demonstration Workflow

The recommended Stage 3 demonstration sequence is:

1. Open the guided tour and introduce SunShift.
2. Navigate to historical solar forecasting.
3. Explain the 2015–2018 training period and 2019 evaluation period.
4. Demonstrate P10, P50 and P90 predictions.
5. Show the three forecasting benchmarks.
6. Open a configured site in future simulation mode.
7. Demonstrate critical, essential and flexible load allocation.
8. Show battery and backup constraints.
9. Run a cloud or supply-failure sandbox scenario.
10. Explain unserved energy and reserve alerts.
11. Open building monitoring and explain available records.
12. Demonstrate the daily summary and CSV export.

All simulated outcomes must be clearly identified as simulations.

---

## 14. Testing and Validation

The project includes backend tests and frontend production-build validation.

Recommended validation areas:

- Forecasting model availability.
- Missing weather handling.
- Missing target handling.
- User settings validation.
- Load share validation.
- Battery energy accounting.
- No simultaneous battery charging and discharging.
- Priority load protection.
- Flexible job deadlines.
- Grid and coal failure scenarios.
- Building reading validation.
- CSV import limits.
- API health.
- Frontend production build.
- Deployment health checks.

Test results should be verified against the current application before being reported as successful.

---

## 15. Limitations and Scope

SunShift is an educational and operational-planning prototype.

The following limitations are important:

1. Historical national German data does not represent measured Indian campus or sector-specific demand.
2. Historical recorded weather is not equivalent to an operational day-ahead weather forecast.
3. Future simulations reuse historical reference measurements.
4. The energy scheduler is a rule-based sequential heuristic, not a globally optimal energy optimizer.
5. Scheduled flexible jobs are not guaranteed to complete.
6. Building monitoring depends on user-provided records.
7. Building scenarios do not automatically infer equipment demand or energy savings.
8. No physical switching hardware is integrated.
9. No real equipment is controlled.
10. Cost and carbon savings are not calculated or claimed without independently sourced tariffs and emissions factors.

**Energy allocation is simulated accounting. Physical separation of supply would require appropriate electrical circuits, switching hardware and qualified engineering validation.**

---

## 16. Deployment

The project includes Docker-based deployment configuration.

Files include:

```text
Dockerfile
render.yaml
deployment/demo_site.json
publish-source.ps1
```

The public demonstration is read-only for persistent data changes and uses explicitly illustrative deployment assumptions.

It does not expose private site settings or real building readings.

The deployment requires approved legal metadata and a valid contact email configuration.

The public demo must be tested for:

- Container build success.
- Application startup.
- Health checks.
- Cold-start behaviour.
- Forecast performance.
- Memory and CPU usage.
- Read-only access restrictions.

A Docker configuration alone does not establish deployment readiness.

---

## 17. Future Enhancements

Potential future development includes:

- Real-time solar inverter integration.
- Smart meter connectivity.
- ESP32-based sensor integration.
- Live weather forecast API integration.
- Indian site-specific model training and validation.
- More advanced mathematical optimization.
- HVAC and lighting optimization.
- Water and pump monitoring.
- EV charging coordination.
- Building-level energy benchmarking.
- Role-based access control.
- Multi-site energy management.
- Independently validated cost and carbon reporting.

These are planned enhancements, not claims of currently implemented functionality.

---

## 18. Project Vision

SunShift aims to make renewable-energy planning more understandable and actionable by bringing forecasting, energy allocation and green-building intelligence together.

The long-term vision is to support more informed energy decisions across campuses, buildings and facilities while maintaining transparency about data quality, forecast uncertainty and operational limitations.

---

## 19. Team

**SunShift – Project Team**

- Jahnavi Kagitha
- Atluri Karthikeyan Chowdary
- Bhavya Bejawada

**Project:** SunShift  
**Problem Statement:** PS-CLEAN-04  
**Review:** Stage 3 – Time-Loop MVP Review  
**Date:** 23 December 2026

---

## 20. Acknowledgement

We acknowledge Open Power System Data (OPSD) as the source of historical electricity and weather datasets used in this prototype.

The project is developed as a decision-support and simulation platform for exploring renewable-energy forecasting, priority-based energy planning and green-building intelligence.

---

**SunShift – Forecast Smarter. Plan Better. Build Greener.** ☀️
