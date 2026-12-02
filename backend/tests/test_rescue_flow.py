"""救护再收治、返站交接与放归复核的业务流程测试。"""
from __future__ import annotations

import importlib

import pytest
from fastapi.testclient import TestClient

ANIMAL = "藏羚羊#A034"
ANIMAL_PATH = "%E8%97%8F%E7%BE%9A%E7%BE%8A%23A034"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKBENCH_DB", str(tmp_path / "workbench.sqlite3"))
    import app.store as store_module
    import app.services.rescue_flow as flow_module
    import app.services.rescue_record as rescue_module
    import app.services.__init__ as services_module
    import app.routers.resource as resource_module
    import app.routers.rescue_flow as flow_router
    import app.routers.cross_module as cross_module
    import app.routers as routers_module
    import app.main as main_module

    for module in (
        store_module, flow_module, rescue_module, services_module,
        resource_module, flow_router, cross_module, routers_module, main_module,
    ):
        importlib.reload(module)
    return TestClient(main_module.app)


def _readmit(client, rescue_id=1, release_id=1, symptoms="旧伤复发"):
    return client.post('/api/rescue-flow/readmits', json={
        "rescue_record_id": rescue_id,
        "release_id": release_id,
        "symptoms": symptoms,
        "doctor": "李雪茹",
    }).json()


def _drive_to_admission(client, handover_id=1, group="可可西里运输一组"):
    client.post(f'/api/rescue-flow/handovers/{handover_id}/pickup',
                json={"group": group, "request_id": f"p-{group}"})
    client.post(f'/api/rescue-flow/handovers/{handover_id}/return-trip',
                json={"group": group, "itinerary": "返站"})
    arrival = client.post(f'/api/rescue-flow/handovers/{handover_id}/arrival',
                          json={"group": group, "credential": f"C-{handover_id}"}).json()
    return client.post(f'/api/rescue-flow/handovers/{handover_id}/admit',
                       json={"receiver": "陈小东",
                             "credential": arrival["data"]["运送凭据"]}).json()


def test_doctor_readmit_cancels_release_and_keeps_original_acceptance(client):
    result = _readmit(client)
    assert result["ok"], result["message"]

    release = client.get('/api/rescue-flow/releases/1').json()
    assert release["release"]["status"] == "未执行"
    assert release["executed"] is False
    assert release["original_acceptance"]["接领人"] == "扎西"
    assert release["original_acceptance"]["接领时间"]
    assert "旧伤复发" in release["cancel_reason"]

    handover = client.get('/api/rescue-flow/handovers/1').json()
    assert handover["cancel_reason"] == release["cancel_reason"]
    assert handover["handover"]["status"] == "放归已撤销"


def test_old_release_cannot_continue_to_release_point(client):
    _readmit(client)
    result = client.post('/api/rescue-flow/handovers/1/release-delivery',
                         json={"group": "可可西里运输一组", "request_id": "x"}).json()
    assert result["ok"] is False
    assert "撤销" in result["message"]


def test_concurrent_pickup_only_one_group_wins(client):
    _readmit(client)
    first = client.post('/api/rescue-flow/handovers/1/pickup',
                        json={"group": "可可西里运输一组", "request_id": "a"}).json()
    second = client.post('/api/rescue-flow/handovers/1/pickup',
                         json={"group": "站内救护运输组", "request_id": "b"}).json()
    assert first["ok"] is True
    assert second["ok"] is False
    assert second["data"]["返站组"] == "可可西里运输一组"

    # 重试同一确认请求返回第一次的办理结果。
    retry = client.post('/api/rescue-flow/handovers/1/pickup',
                        json={"group": "可可西里运输一组", "request_id": "a"}).json()
    assert retry["ok"] is True
    assert retry["data"]["受理号"] == first["data"]["受理号"]


def test_group_switch_requires_handover_before_return_trip(client):
    _readmit(client)
    client.post('/api/rescue-flow/handovers/1/pickup',
                json={"group": "站内救护运输组", "request_id": "s"})

    too_early = client.post('/api/rescue-flow/handovers/1/return-trip',
                            json={"group": "站内救护运输组", "itinerary": "返站"}).json()
    assert too_early["ok"] is False
    assert "交接" in too_early["message"]

    original_trip = client.post('/api/rescue-flow/handovers/1/return-trip',
                                json={"group": "可可西里运输一组", "itinerary": "返站"}).json()
    assert original_trip["ok"] is False

    transfer = client.post('/api/rescue-flow/handovers/1/transfer', json={
        "from_group": "可可西里运输一组",
        "to_group": "站内救护运输组",
        "note": "交接点现场交出",
        "request_id": "t",
    }).json()
    assert transfer["ok"] is True

    after = client.post('/api/rescue-flow/handovers/1/return-trip',
                        json={"group": "站内救护运输组", "itinerary": "返站"}).json()
    assert after["ok"] is True


def test_original_group_can_return_without_transfer(client):
    _readmit(client)
    client.post('/api/rescue-flow/handovers/1/pickup',
                json={"group": "可可西里运输一组", "request_id": "o"})
    trip = client.post('/api/rescue-flow/handovers/1/return-trip',
                       json={"group": "可可西里运输一组", "itinerary": "直接返站"}).json()
    assert trip["ok"] is True


def test_only_current_group_can_register_arrival_and_admit_by_credential(client):
    _readmit(client)
    client.post('/api/rescue-flow/handovers/1/pickup',
                json={"group": "可可西里运输一组", "request_id": "o"})
    client.post('/api/rescue-flow/handovers/1/return-trip',
                json={"group": "可可西里运输一组", "itinerary": "返站"})

    wrong = client.post('/api/rescue-flow/handovers/1/arrival',
                        json={"group": "站内救护运输组"}).json()
    assert wrong["ok"] is False

    arrival = client.post('/api/rescue-flow/handovers/1/arrival',
                          json={"group": "可可西里运输一组", "credential": "RTN-1"}).json()
    assert arrival["ok"] is True

    bad_credential = client.post('/api/rescue-flow/handovers/1/admit',
                                 json={"receiver": "陈小东", "credential": "nope"}).json()
    assert bad_credential["ok"] is False

    admitted = client.post('/api/rescue-flow/handovers/1/admit',
                           json={"receiver": "陈小东", "credential": "RTN-1"}).json()
    assert admitted["ok"] is True

    release = client.get('/api/rescue-flow/releases/1').json()
    assert release["release"]["status"] == "未执行"
    assert release["executed"] is False
    assert release["original_acceptance"]["接领人"] == "扎西"
    assert release["actual_return"]["返站凭据"] == "RTN-1"


def test_recheck_locates_readmit_record_and_unlocks_release(client):
    _readmit(client)
    _drive_to_admission(client)

    context = client.get('/api/rescue-flow/recheck/context?sample=DNA-CLA-034').json()
    assert context["data"]["target_rescue_id"] != 1
    readmit_rescue_id = context["data"]["target_rescue_id"]
    assert context["data"]["sample"]["来源个体"] == ANIMAL
    assert "rescue#1" in context["data"]["sample"]["备注说明"]

    recheck = client.post('/api/rescue-flow/rechecks', json={
        "sample_code": "DNA-CLA-034",
        "reviewer": "李雪茹",
        "result": "完全康复",
        "note": "旧伤愈合",
    }).json()
    assert recheck["ok"] is True
    recheck_id = recheck["data"]["recheck"]["id"]

    # 旧救护记录不能再用过去的完全康复记录确认放归。
    legacy = client.post('/api/rescue_record/1/actions', json={"action": "确认放归"}).json()
    assert legacy["ok"] is False

    applied = client.post('/api/rescue-flow/releases', json={
        "rescue_record_id": readmit_rescue_id,
        "recheck_id": recheck_id,
        "destination": "卓乃湖东南岸原栖息地",
        "original_group": "可可西里运输一组",
        "handover_point": "卓乃湖站外固定交接点",
        "applicant": "李雪茹",
    }).json()
    assert applied["ok"] is True
    assert applied["data"]["release"]["复核ID"] == recheck_id

    # 未使用本次复核的记录仍不能确认放归。
    old_again = client.post('/api/rescue_record/1/actions', json={"action": "确认放归"}).json()
    assert old_again["ok"] is False

    trace = client.get(f'/api/rescue-flow/animal/{ANIMAL_PATH}').json()
    assert trace["invariant_ok"] is True
    assert trace["active_release_id"] == applied["data"]["release"]["id"]
    assert trace["active_admission_id"] is None


def test_release_and_admission_never_active_together(client):
    _readmit(client)
    trace = client.get(f'/api/rescue-flow/animal/{ANIMAL_PATH}').json()
    assert trace["invariant_ok"] is True
    assert trace["active_release_id"] is None
    assert trace["active_admission_id"] is not None

    # 已生效收治时不能再申请新的放归。
    blocked = client.post('/api/rescue-flow/releases', json={
        "rescue_record_id": 7,
        "recheck_id": 1,
        "destination": "卓乃湖",
        "applicant": "李雪茹",
    }).json()
    assert blocked["ok"] is False


def test_second_readmit_cycle_keeps_history(client):
    _readmit(client)
    _drive_to_admission(client)
    client.post('/api/rescue-flow/rechecks', json={
        "sample_code": "DNA-CLA-034", "reviewer": "李雪茹", "result": "完全康复"})
    first_new = client.post('/api/rescue-flow/releases', json={
        "rescue_record_id": 7, "recheck_id": 1, "destination": "卓乃湖",
        "original_group": "可可西里运输一组", "applicant": "李雪茹"}).json()
    assert first_new["ok"] is True

    second = _readmit(client, rescue_id=7, release_id=first_new["data"]["release"]["id"])
    assert second["ok"] is True

    trace = client.get(f'/api/rescue-flow/animal/{ANIMAL_PATH}').json()
    assert trace["invariant_ok"] is True
    types = [row.get("收治类型") for row in trace["rescue_records"]]
    assert "再收治" in types
    assert len(trace["readmits"]) == 2
    assert len(trace["releases"]) == 2
