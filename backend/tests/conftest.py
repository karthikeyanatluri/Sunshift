import pytest
from backend.app.settings import Settings
@pytest.fixture
def settings():
    return Settings(solar_capacity=500,peak_demand=600,critical=20,essential=50,flexible=30,jobs=[],battery_capacity=1000,charge_power=250,discharge_power=250,battery_min=20,battery_max=90,battery_start=50,charge_eff=95,discharge_eff=95,coal_min=100,coal_max=600,ramp_up=100,ramp_down=100,grid_enabled=False,grid_limit=200,reserve_winter=100,reserve_summer=100,reserve_other=100,low_battery=30,forecast_shortfall=25,deadline_warning=2,cloud=100,cloud_loss=75,demand_change=0,cloud_start=12)
