"""One-hour battery accounting."""
class Battery:
    def __init__(self,s,enabled=True,start=None):
        self.s=s;self.enabled=enabled
        self.minimum=s.battery_capacity*s.battery_min/100
        self.maximum=s.battery_capacity*s.battery_max/100
        self.soc=s.battery_capacity*(s.battery_start if start is None else start)/100 if enabled else 0.
        self.charge_kw=self.discharge_kw=0.
    def reset(self):self.charge_kw=self.discharge_kw=0.
    def discharge(self,need,reserve=0):
        if not self.enabled or self.charge_kw>0:return 0.
        power=max(0,min(need,self.s.discharge_power-self.discharge_kw,(self.soc-self.minimum-reserve)*self.s.discharge_eff/100))
        self.soc-=power/(self.s.discharge_eff/100);self.discharge_kw+=power
        return power
    def charge(self,supply):
        if not self.enabled or self.discharge_kw>0:return 0.
        power=max(0,min(supply,self.s.charge_power-self.charge_kw,(self.maximum-self.soc)/(self.s.charge_eff/100)))
        self.soc+=power*self.s.charge_eff/100;self.charge_kw+=power
        return power
