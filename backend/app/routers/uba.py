import csv
import io
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Query
from pydantic import ValidationError
from sqlalchemy import select
from app.core.config import get_settings
from app.core.dependencies import require
from app.database.connection import get_db
from app.models import AuthenticationEvent, BehaviourPrediction, BehaviourProfile
from app.repositories.common import page
from app.services.uba import Input, active_model, record

router = APIRouter(prefix="/uba",tags=["User Behaviour Analytics"],dependencies=[Depends(require("network:read"))])


@router.post("/manual",dependencies=[Depends(require("network:predict"))])
def manual(body:Input,db=Depends(get_db)):
    try:
        return record(db, body, "manual", active_model(db))
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None


@router.post("/predict-batch",dependencies=[Depends(require("network:predict"))])
def upload(file:UploadFile=File(...),db=Depends(get_db)):
    settings = get_settings()
    raw = file.file.read(settings.max_upload_bytes+1)
    if len(raw)>settings.max_upload_bytes:
        raise HTTPException(413,"CSV exceeds file limit")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),strict=True)
        headers = reader.fieldnames or []
        if not {"user_id","login_timestamp","login_status"} <= set(headers) or len(headers)!=len(set(headers)) or set(headers)-set(Input.model_fields)-{"label"}:
            raise HTTPException(422,"Unexpected or missing authentication CSV headers")
        rows = []
        rejected = []
        for i, data in enumerate(reader,1):
            if i > settings.max_batch_rows:
                raise HTTPException(413,"CSV exceeds row limit")
            try:
                data.pop("label",None)
                rows.append((i,Input.model_validate({k:v for k,v in data.items() if v!=""})))
            except ValidationError:
                rejected.append({"row":i,"reason":"Invalid authentication fields"})
    except (UnicodeError,csv.Error):
        raise HTTPException(422,"Expected a valid UTF-8 CSV") from None
    model = active_model(db)
    items = []
    for i,row in sorted(rows,key=lambda pair:(pair[1].user_id,pair[1].login_timestamp)):
        try:
            with db.begin_nested():
                items.append(record(db,row,"csv",model))
        except ValueError as exc:
            rejected.append({"row":i,"reason":str(exc)})
    suspicious = sum(r["classification"]=="suspicious" for r in items)
    return {"items":items,"normal":len(items)-suspicious,"suspicious":suspicious,"generated_alerts":suspicious,"rejected":rejected}


@router.get("/events")
def events(page_number:int=Query(1,alias="page",ge=1),db=Depends(get_db)):
    stmt = select(AuthenticationEvent,BehaviourProfile,BehaviourPrediction).join(BehaviourProfile).join(
        BehaviourPrediction,BehaviourPrediction.event_id==AuthenticationEvent.event_id).order_by(AuthenticationEvent.login_timestamp.desc())
    return [{"id":str(e.event_id),"subject":p.subject,"source":p.source,"input":e.details,**b.assessment} for e,p,b in db.execute(stmt.offset((page_number-1)*25).limit(25))]


@router.get("/profiles")
def profiles(page_number:int=Query(1,alias="page",ge=1),db=Depends(get_db)):
    return page(db,select(BehaviourProfile).order_by(BehaviourProfile.source,BehaviourProfile.subject),page_number,25)


@router.get("/evaluation")
def evaluation(db=Depends(get_db)):
    model=active_model(db)
    return {"version":model.model_version,"train":model.training_records,"validation":model.training_parameters["validation_rows"],
            "test":model.testing_records,"metrics":model.evaluation_metrics}

