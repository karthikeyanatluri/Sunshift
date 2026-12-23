"""Compute a training-only reserve suggestion using expanding yearly folds."""
import json
import pandas as pd
from backend.app.data import load_data
from backend.app.profile import profile,season
from backend.app.config import PROFILE_FILE
from backend.app.features import make_features
from backend.app.forecast import train_models,predict_raw
def main():
    frame,_=load_data()
    training=frame.loc[(frame.index>="2015-01-01")&(frame.index<"2019-01-01")]
    info=profile(training);features=make_features(frame);gaps=[]
    for year in (2017,2018):
        past=training.loc[training.index.year<year]
        validation=training.loc[training.index.year==year]
        models=train_models(past,features.loc[past.index])
        pred=predict_raw(models,features.loc[validation.index])
        gap=(pred.p50-pred.p10).clip(lower=0)
        daily=gap.resample("D").sum()
        gaps.extend((season(d.month),float(v/info["scaling"]["solar_mw"])) for d,v in daily.items())
    info["suggested_reserve_fraction"]={s:float(pd.Series([v for k,v in gaps if k==s]).quantile(.8)) for s in ("winter","summer","other")}
    PROFILE_FILE.write_text(json.dumps(info,indent=2),encoding="utf-8")
if __name__=="__main__":main()
