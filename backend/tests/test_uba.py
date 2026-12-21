from datetime import datetime, timedelta, timezone
from uuid import uuid4
import pytest
from test_integration import integration, login
from ml.uba.detection import DEFAULTS, features, observation

pytestmark = pytest.mark.integration


def test_uba_workflows(integration):
    client, db, admin, viewer, password = integration
    for _ in range(3):
        assert client.post("/api/v1/auth/login",json={"identifier":admin.username,"password":"incorrect"}).status_code==401
    login(client,admin.username,password)
    base="/api/v1"
    def get(path):
        response=client.get(base+path)
        assert response.status_code==200,response.text
        return response.json()
    before=get("/dashboard/summary")
    assert before["failed_logins"]>=3 and before["successful_logins"]>=1
    live=next(e for e in get("/uba/events") if e["source"]=="live" and e["subject"]==str(admin.user_id) and e["input"]["login_status"]=="success")
    assert "Success after multiple failures" in live["rules"]
    assert password not in str(live)
    row=dict(user_id="sim-test",login_timestamp="2025-01-01T00:00:00Z",login_status="failure",failed_attempts=5)
    response=client.post(base+"/uba/manual",json=row)
    assert response.status_code==200,response.text
    assert response.json()["classification"]=="suspicious"
    csv="user_id,login_timestamp,login_status,failed_attempts,label\nsim-test,2025-01-01T00:00:00Z,failure,5,normal\nsim-test,invalid,failure,0,suspicious\n"
    batch=client.post(base+"/uba/predict-batch",files={"file":("events.csv",csv,"text/csv")})
    assert batch.status_code==200,batch.text
    report=batch.json()
    assert report["suspicious"]==report["generated_alerts"]==len(report["rejected"])==1
    assert get("/dashboard/summary")["authentication_events"]==before["authentication_events"]+2
    assert {"live","manual","csv"} <= {p["source"] for p in get("/uba/profiles")["items"]}
    assert all(a["source_module"]=="uba" for a in get("/alerts?source_module=uba")["items"])
    assert get("/uba/evaluation")["test"]==1500
    login(client,viewer.username,password)
    assert client.post(base+"/uba/manual",json=row).status_code==403


def test_personal_hours_and_cold_start():
    def event(day,hour):
        return observation(dict(login_timestamp=f"2025-01-{day:02}T{hour:02}:00:00Z",login_status="success"))
    current=event(10,22)
    night=[event(d,22) for d in range(1,8)]
    day=[event(d,10) for d in range(1,8)]
    assert features(current,night,0,DEFAULTS)[0][0]==0
    assert features(current,day,0,DEFAULTS)[0][0]==12
    assert features(current,[],0,DEFAULTS)[1]==0

