"""User-provided campus settings; never implicitly create a profile."""
import json
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator
from .config import SETTINGS_FILE
from .data import DataError
from .guards import validate_numbers

class Job(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    name: str=Field(min_length=1,max_length=200)
    kind: Literal["other","EV charging","water pump","pre-cooling"]|None=None
    power: float=Field(gt=0)
    duration: int=Field(gt=0,le=24)
    usual: int=Field(ge=0,le=23)
    earliest: int=Field(ge=0,le=23)
    deadline: int=Field(gt=0,le=24)
    season: Literal["all","winter","summer","other"]
    @model_validator(mode="after")
    def check(self):
        validate_numbers(self)
        if not self.earliest<=self.usual or self.usual+self.duration>self.deadline:
            raise ValueError("Job usual time must fit within earliest start and deadline")
        return self

class Settings(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    solar_capacity: float=Field(gt=0)
    peak_demand: float=Field(gt=0)
    critical: float=Field(ge=0,le=100)
    essential: float=Field(ge=0,le=100)
    flexible: float=Field(ge=0,le=100)
    jobs: list[Job]=Field(max_length=100)
    battery_capacity: float=Field(gt=0)
    charge_power: float=Field(ge=0)
    discharge_power: float=Field(ge=0)
    battery_min: float=Field(ge=0,le=100)
    battery_max: float=Field(ge=0,le=100)
    battery_start: float=Field(ge=0,le=100)
    charge_eff: float=Field(ge=0.000001,le=100)
    discharge_eff: float=Field(ge=0.000001,le=100)
    coal_min: float=Field(ge=0)
    coal_max: float=Field(ge=0)
    ramp_up: float=Field(gt=0)
    ramp_down: float=Field(gt=0)
    grid_enabled: bool
    grid_limit: float=Field(ge=0)
    reserve_winter: float=Field(ge=0)
    reserve_summer: float=Field(ge=0)
    reserve_other: float=Field(ge=0)
    low_battery: float=Field(ge=0,le=100)
    forecast_shortfall: float=Field(ge=0,le=100)
    deadline_warning: int=Field(ge=0,le=24)
    cloud: float=Field(ge=0,le=100)
    cloud_loss: float=Field(ge=0,le=100)
    demand_change: float=Field(ge=-100)
    cloud_start: int=Field(ge=0,le=23)
    @model_validator(mode="after")
    def check(self):
        validate_numbers(self)
        if abs(self.critical+self.essential+self.flexible-100)>1e-8:
            raise ValueError("Critical, essential and flexible shares must total 100%")
        if not self.battery_min<=self.battery_start<=self.battery_max or self.battery_min>=self.battery_max:
            raise ValueError("Battery minimum < maximum and starting charge must lie between them")
        if self.coal_min>self.coal_max:
            raise ValueError("Coal minimum cannot exceed maximum")
        if max(self.reserve_winter,self.reserve_summer,self.reserve_other)>(self.battery_max-self.battery_min)/100*self.battery_capacity+1e-9:
            raise ValueError("Emergency reserve exceeds usable battery capacity")
        if len({j.name for j in self.jobs})!=len(self.jobs):
            raise ValueError("Job names must be unique")
        return self

def read_settings(required=True):
    if not SETTINGS_FILE.exists():
        if required: raise DataError("Setup required: enter " + ", ".join(Settings.model_fields))
        return None
    try: return Settings.model_validate_json(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception as e: raise DataError(f"Invalid saved settings: {e}") from e

def save_settings(value):
    temp=SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(value.model_dump_json(indent=2),encoding="utf-8")
    temp.replace(SETTINGS_FILE)
    return value
