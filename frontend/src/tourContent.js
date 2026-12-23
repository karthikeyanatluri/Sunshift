export const pageDescriptions = {
  'Buildings':'Monitor user-entered equipment, readings and recommendations.',
  'Alerts':'Review building and site warnings.',
  'Setup':'Enter your own site capacity, load shares, equipment limits and flexible jobs.',
  'Overview':'Replay a selected day to see how the site meets its electricity demand.',
  'Forecast':'Compare predicted solar power with actual generation and measure prediction accuracy.',
  'Energy plan':'See how solar, battery storage and backup power work together.',
  'Sandbox':'Test unexpected weather or demand changes without modifying the original schedule.',
  'Daily summary':'Review the day, compare storage scenarios and export the results.'
};

export const steps = [
  {
    page:'Overview', title:'Welcome to SunShift', description:'Imagine you manage energy for a home, office, hospital, factory, campus or any building site. SunShift helps you predict solar generation, plan other electricity sources and avoid power shortages.',
    flow:['Historical solar + weather','AI solar forecast','Energy plan','Test & review'],
    items:[
      ['The problem','Sunlight changes throughout the day, but the site needs electricity even when solar generation falls.'],
      ['The solution','Use a solar forecast to plan backup power, store surplus energy in a battery and use it when necessary.'],
      ['The data','Historical German solar, demand and weather observations scaled to a simulated site. Training: 2015-2018; evaluation: 2019. This is not a live site or a live weather forecast.']
    ], action:'Start with Overview. The tour will take you through every major control, chart, metric and report.'
  },
  {
    page:'Overview', title:'Navigation and the date selector', description:'The left menu contains eight parts of the energy management workflow.',
    items:[
      ['Setup','Enter and save your site settings before planning. Forecast can still show national data in MW.'],
      ['Overview','See the electricity supply and demand at a chosen hour.'],
      ['Forecast','See what the model predicts and how accurate it is.'],
      ['Energy plan','Understand how supply and storage are scheduled and dispatched.'],
      ['Sandbox','Experiment with scenarios such as clouds and demand spikes.'],
      ['Daily summary','Compare the entire day and download the report.'],
      ['Data mode','Historical 2019 is recorded evaluation. Future simulation reuses the same month and day from 2019 (Feb 29 uses Feb 28). Imported data uses your own 7 days of solar history and day-ahead planned demand and weather; import the CSV in Setup.'],
      ['UTC date','Choose a date including 2026 in either newer mode. Charts use Berlin local time, so the last hour may fall on the next local date.'],
      ['Quick tour','Reopen this walkthrough whenever you need help.']
    ], action:'Complete Setup before using the planner. Choose a mode and date; use the source notice to understand the result.'
  },
  {
    page:'Overview', title:'Read the dashboard and replay time', description:'Use this page to understand what is happening at a specific hour.',
    items:[
      ['Replay hour','Drag the slider or press Play day to move through the selected 24 hours. The vertical chart marker follows the current hour.'],
      ['Solar (kW)','Power generated from sunlight. It usually rises during the day and falls near sunset.'],
      ['Demand (kW)','Power the site requires during that hour.'],
      ['Battery (%)','How much energy remains stored, expressed as a percentage of its capacity.'],
      ['Coal backup (kW)','Scheduled and adjusted backup supply delivered through the grid, not an on-site coal plant.'],
      ['Unserved (kWh)','Energy demand that could not be met during that hour. Ideally this is zero.'],
      ['Generation and demand chart','Compare the solar, demand and backup lines across the day. Hover over the chart to inspect the exact values.'],
      ['Latest alerts','Warnings and suggested operator actions that have appeared up to the selected hour.']
    ], action:'Play the day and watch how solar, demand and battery levels change.'
  },
  {
    page:'Forecast', title:'Read the solar prediction chart', description:'The AI estimates how much solar power is likely to be available in each hour using historical information and recorded weather.',
    items:[
      ['P10 · lower estimate','A lower solar prediction that helps prepare for weak generation.'],
      ['P50 · median estimate','The model’s middle prediction used in day-ahead planning.'],
      ['P90 · upper estimate','A higher solar prediction representing stronger output.'],
      ['P10-P90 shaded band','An uncertainty range intended to contain roughly 80% of observations, not a guarantee. Wider means a less precise prediction.'],
      ['Actual solar line','The recorded solar generation, used afterward to evaluate predictions.'],
      ['Time and power axes','Horizontal: Berlin local hour. Vertical: solar power in kilowatts (kW).'],
      ['No-weather model','If temperature or radiation is missing, a fallback model uses historical solar and calendar information.']
    ], action:'Compare the actual line with P50 and see whether it lies inside the shaded range.'
  },
  {
    page:'Forecast', title:'Understand accuracy and data quality', description:'These numbers help judge whether the forecast is useful, rather than simply trusting an AI prediction.',
    items:[
      ['MAE (kW)','Average absolute difference between P50 and actual solar output. Lower is better.'],
      ['RMSE (kW)','An error score that penalizes large prediction misses more strongly. Lower is better.'],
      ['P10 / P50 / P90 pinball loss','Measures how well each quantile is estimated, weighing under- and overprediction differently. Lower is better.'],
      ['Coverage (%)','Percentage of daylight observations inside P10-P90. Compare with the approximate 80% target.'],
      ['Yesterday MAE','A simple benchmark: predict the same solar output as 24 hours earlier. Compare it with the model MAE.'],
      ['Selected day vs 2019 test','One day shows local performance; the full-year test shows broader performance on unseen historical data.'],
      ['Data quality table','Shows missing hours, duplicate records, invalid negative physical readings and unavailable measurements. Missing values are handled explicitly, not invented.']
    ], action:'Compare MAE to Yesterday MAE. Look at both the selected day and full-year results. Recorded weather makes this a retrospective test, not a real day-ahead forecast.'
  },
  {
    page:'Energy plan', title:'Read the supply and battery chart', description:'Forecasts inform the plan. The dispatch simulation then uses actual demand and solar output to calculate how the system responds.',
    items:[
      ['Solar, coal, battery discharge and grid bars','Stacked bars show the power supplied by each source during each hour.'],
      ['Demand line','Compare the amount of required power with the available supply. Additional supply may be used to charge storage or be curtailed.'],
      ['Battery charge line (%)','Shows the state of charge remaining, read against the right-hand percentage axis.'],
      ['Battery charging / discharging','Surplus supply may charge the battery; available stored energy can help meet deficits. A minimum and maximum charge protect it.'],
      ['Grid import','Optional additional grid supply, distinct from the coal-based backup schedule; controlled by your setup.'],
      ['Backup ramp limit','Backup power cannot change instantly; its rate of change is constrained.']
    ], action:'Look at the evening hours, when solar tends to fall. Check how the battery and backup power respond.'
  },
  {
    page:'Energy plan', title:'Read the dispatch table and comparison', description:'The hourly table explains where power goes and why a shortage or surplus occurs.',
    items:[
      ['Solar / Demand','Observed hourly generation and required power, in kW.'],
      ['Scheduled coal / Coal','Backup power planned ahead using the forecast versus the backup power dispatched in the simulation.'],
      ['Discharge / Charge / Battery %','Power supplied from storage, power sent into storage, and resulting battery charge level.'],
      ['Grid / Unserved','Extra grid supply and unmet energy demand. Unserved energy is a shortage, not a supply source.'],
      ['Curtailed / Reserve','Curtailed energy is unused surplus. Reserve is estimated deliverable battery energy to retain against near-term forecast uncertainty.'],
      ['With battery vs no battery','Compare daily solar, backup, grid import, unused surplus and unmet demand under two separately planned scenarios.'],
      ['kW vs kWh','kW measures power; kWh measures energy over time. A constant 100 kW for one hour produces 100 kWh.']
    ], action:'Check whether storage reduces the daily unserved energy, backup consumption or curtailed surplus.'
  },
  {page:'Buildings',title:'Add buildings, floors and zones',description:'Building filters show records you have saved. An empty list means no records exist yet, not a broken control.',flow:['Building record','Floor and zone','Equipment','Save building settings'],items:[['Open building setup','From Buildings, choose Manage buildings, floors and zones. This opens Building setup directly.'],['Add building','Enter a unique building name and choose a type, such as an office, home, hospital, factory or classroom. Floor area is optional.'],['Add floor and zone','Choose the building, enter a floor such as Ground and a zone such as Classroom. Repeat for additional rooms and floors.'],['Example layout','Choose an example sector, then Add example building layout to create clearly labelled example structures. They contain no readings, equipment or area values. Review them before saving.'],['Drawing import','In Building setup choose Drawing. Upload a PDF or SVG with text labels, or upload a scanned drawing or image for optional local OCR. If the OCR engine is unavailable, enter labels manually. Select the correct room names, enter building and floor, then review the staged records. Do not assume sizes or equipment from a drawing.'],['Save building settings','Save the records, then choose Open Buildings. The filters will now contain the saved names.']],action:'Try the example layout or enter your own site records. Save, then select a building, floor and zone.'},
  {page:'Buildings',title:'Use building filters and enter readings',description:'The filters narrow the displayed locations and equipment; latest monitoring is separate from historical site replay.',items:[['Building, floor and zone','Select a building to narrow the floors, then a floor to narrow the zones. All buildings, All floors and All zones clear that part of the filter. The directory and zone list show registered records.'],['Add equipment','In Building setup select a registered zone, name the equipment, choose HVAC, lighting, water pump, sensor or other, choose its demand class and protection status. Enter measured limits only. Save building settings.'],['Enter reading','On Buildings choose equipment, enter a timestamp including timezone, choose a measure, enter its value in the shown unit and select Save reading. No personal identities.'],['Import CSV','Use columns timestamp, building, floor, zone, equipment, measure, value, unit. Names must match registered equipment and timestamps must include timezone. Rejected rows show a reason.'],['Power and water','See total equipment power, HVAC, lighting and tank level within the selected location. Missing readings remain Not available.'],['Recommendations and alerts','Review reasons and values and approve or reject simulation-only recommendations. Reconciliation with site demand stays site-wide.']],action:'Select a saved location, then register equipment and add a real reading. Check the table and power chart. The example layout alone does not generate energy.'},
  {
    page:'Sandbox', title:'Run a what-if experiment', description:'Change conditions and see the impact. The original day-ahead coal schedule stays fixed.',
    items:[
      ['Sunny day','Uses observed historical solar output without added cloud attenuation; it does not invent clear-sky data.'],
      ['Sudden cloud at 12:00','Applies a major reduction in solar generation from noon Berlin time onward.'],
      ['Low battery / Missing weather','Starts with the configured minimum battery charge or tests the fallback forecast without weather inputs. Presets run automatically.'],
      ['Cloud cover / Cloud start hour','Control the strength and timing of additional solar reduction. At full cloud cover, solar is reduced by the user-entered solar loss after the chosen hour.'],
      ['Demand change','Increase or decrease the site electricity demand relative to the original day.'],
      ['Battery start / Coal ramp','Set initial battery charge and the permitted change in backup power per hour.'],
      ['Grid import / Missing weather','Allow additional grid supply or switch to the fallback forecast for the simulated response.'],
      ['Run / Reset','Run applies the selected controls; Reset restores defaults and clears the result.']
    ], action:'Try Sudden cloud at 12:00. Then increase starting battery charge and run again to see how storage changes the result.'
  },
  {
    page:'Sandbox', title:'Interpret your experiment', description:'The simulation results let you compare the unchanged original conditions with the hypothetical conditions you selected.',
    items:[
      ['Before and after table','Compare total solar energy, backup, grid import, curtailed energy and unmet demand.'],
      ['Before chart','Original selected-day dispatch with default operating conditions.'],
      ['After chart','Dispatch under your changed conditions. Compare supply, demand and battery level at the same hours.'],
      ['Simulation alerts','Review unmet demand, low battery, below-forecast solar, backup ramp limits and other warnings.'],
      ['What success means','A useful plan meets demand while reducing unnecessary backup use and wasted surplus; there may be trade-offs.']
    ], action:'Look first for unserved energy; then compare coal backup and curtailed energy. A scenario is a hypothetical test, not a live control system.'
  },
  {
    page:'Daily summary', title:'Evaluate and export the day', description:'Bring prediction accuracy and energy results together for a report or a demonstration.',
    items:[
      ['Daily forecast accuracy','Daylight-only MAE, RMSE, quantile losses, coverage and yesterday benchmark.'],
      ['Energy and storage table','Daily solar, coal, grid, battery charge/discharge, total demand, peak demand, curtailment, unserved energy, peak reserve and spare storage capacity at the end.'],
      ['With / without battery','Compare energy outcomes between storage and no-storage planning. These are separate schedules, unlike the Sandbox’s fixed-schedule experiment.'],
      ['Download CSV','Export the selected date’s energy comparisons and forecast metrics to open in Excel or use in presentations.'],
      ['Important limitations','The site is simulated. Historical weather is recorded, not forecast. Results demonstrate the planning approach but do not prove real-world future accuracy.']
    ], action:'Finish the tour, complete Setup, then start from Overview, and follow the workflow: Forecast → Energy plan → Sandbox → Daily summary.'
  }
];

