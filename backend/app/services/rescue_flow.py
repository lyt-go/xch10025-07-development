"""救护再收治与返站交接领域服务。

覆盖一条跨模块业务链：
    放归准备 → 值班医生再收治（独立回执） → 运输工作台接运冲突
    → 动物返站 → 站内收治 → 实验班康复复核 → 医生重新申请放归

所有状态流转都集中在服务层，并且一次业务动作只用一个写事务，保证：
* 旧放归被撤销的同一刻就生成再收治记录，不存在“既生效放归、又生效收治”的瞬间；
* 两个运输组同时确认接运时只有一个组被受理；
* 同一确认请求重试返回第一次的办理结果。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

MODULE_RELEASE = "rescue_release"
MODULE_HANDOVER = "rescue_handover"
MODULE_READMIT = "rescue_readmit"
MODULE_RECHECK = "rescue_recheck"

# 放归处置中仍然“生效”的状态；未执行、已撤销都不再生效。
ACTIVE_RELEASE_STATUS = {"待放归", "待接领", "运输交接中", "已放归"}
# 收治处置中仍然“生效”的状态；复核康复后关闭。
ACTIVE_ADMISSION_STATUS = {"待返站接运", "已收治"}

ORIGINAL_GROUP_FALLBACK = "可可西里运输一组"
STATION_GROUP = "站内救护运输组"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


def _animal_name(value: str) -> str:
    return str(value or "").split("#")[0].strip()


def _rescue_rows(animal: str) -> list[dict[str, Any]]:
    return [r for r in store.rows("rescue_record") if r.get("救护对象") == animal]


def _release_rows(animal: str) -> list[dict[str, Any]]:
    return [r for r in store.rows(MODULE_RELEASE) if r.get("救护对象") == animal]


def _handover_rows(animal: str) -> list[dict[str, Any]]:
    return [r for r in store.rows(MODULE_HANDOVER) if r.get("救护对象") == animal]


def _readmit_rows(animal: str) -> list[dict[str, Any]]:
    return [r for r in store.rows(MODULE_READMIT) if r.get("救护对象") == animal]


def _recheck_rows(animal: str) -> list[dict[str, Any]]:
    return [r for r in store.rows(MODULE_RECHECK) if r.get("来源个体") == animal]


def _active_release(animal: str) -> dict[str, Any] | None:
    for row in _release_rows(animal):
        if row.get("status") in ACTIVE_RELEASE_STATUS:
            return row
    return None


def _active_admission(animal: str) -> dict[str, Any] | None:
    for row in _readmit_rows(animal):
        if row.get("状态") in ACTIVE_ADMISSION_STATUS:
            return row
    return None


def _seed_workflow() -> None:
    """首次启动时补一条“原定放归、已到站外交接点”的示例，便于演练整条链路。"""
    with store.edit(MODULE_RELEASE, MODULE_HANDOVER, MODULE_READMIT, MODULE_RECHECK):
        releases = store.rows(MODULE_RELEASE)
        if releases:
            return
        releases.append({
            "id": 1,
            "status": "运输交接中",
            "pending": True,
            "abnormal": False,
            "救护记录ID": 1,
            "救护对象": "藏羚羊#A034",
            "放归去向": "卓乃湖东南岸原栖息地",
            "原运输组": ORIGINAL_GROUP_FALLBACK,
            "站内运输组": STATION_GROUP,
            "交接点": "卓乃湖站外固定交接点",
            "接领人": "扎西",
            "接领时间": "2026-06-01 08:20",
            "复核ID": "",
            "原始放归ID": "",
            "取消原因": "",
            "撤销时间": "",
            "实际返站组": "",
            "返站凭据": "",
            "创建时间": "2026-06-01 07:40",
            "备注说明": "原定放归，动物已由原运输组接领并抵达站外固定交接点",
        })
        store.rows(MODULE_HANDOVER).append({
            "id": 1,
            "status": "待接运",
            "pending": True,
            "abnormal": False,
            "放归ID": 1,
            "救护对象": "藏羚羊#A034",
            "交接点": "卓乃湖站外固定交接点",
            "原运输组": ORIGINAL_GROUP_FALLBACK,
            "站内运输组": STATION_GROUP,
            "当前持有组": ORIGINAL_GROUP_FALLBACK,
            "返站组": "",
            "撤销原因": "",
            "接运受理": [],
            "转交记录": [],
            "返站行程": "",
            "到站时间": "",
            "运送凭据": "",
            "收治凭据": "",
            "接收人": "",
            "创建时间": "2026-06-01 07:40",
        })


_seed_workflow()


# ─────────────────────────── 查询 ───────────────────────────

def lists() -> dict[str, Any]:
    return {
        "releases": list(store.rows(MODULE_RELEASE)),
        "handovers": list(store.rows(MODULE_HANDOVER)),
        "readmits": list(store.rows(MODULE_READMIT)),
        "rechecks": list(store.rows(MODULE_RECHECK)),
    }


def animal_trace(animal: str) -> dict[str, Any]:
    active_release = _active_release(animal)
    active_admission = _active_admission(animal)
    return {
        "animal": animal,
        "rescue_records": _rescue_rows(animal),
        "releases": _release_rows(animal),
        "handovers": _handover_rows(animal),
        "readmits": _readmit_rows(animal),
        "rechecks": _recheck_rows(animal),
        "genetic_samples": [
            r for r in store.rows("genetic_sample") if r.get("来源个体") == animal
        ],
        "active_release_id": active_release["id"] if active_release else None,
        "active_admission_id": active_admission["id"] if active_admission else None,
        # 不变量：生效中的放归与生效中的收治不能同时存在。
        "invariant_ok": not (active_release and active_admission),
    }


def release_detail(release_id: int) -> dict[str, Any] | None:
    release = store.find(MODULE_RELEASE, release_id)
    if release is None:
        return None
    handover = next(
        (r for r in store.rows(MODULE_HANDOVER) if int(r.get("放归ID", 0)) == release_id),
        None,
    )
    readmit = next(
        (r for r in store.rows(MODULE_READMIT) if int(r.get("放归ID", 0)) == release_id),
        None,
    )
    rechecks = [
        r for r in store.rows(MODULE_RECHECK)
        if readmit and int(r.get("再收治ID", 0)) == int(readmit.get("id", 0))
    ]
    return {
        "release": release,
        "handover": handover,
        "readmit": readmit,
        "rechecks": rechecks,
        # 第一次准备的真实结果始终可从旧放归回查，不因再收治被覆盖。
        "original_acceptance": {
            "接领人": release.get("接领人", ""),
            "接领时间": release.get("接领时间", ""),
            "放归去向": release.get("放归去向", ""),
        },
        "cancel_reason": release.get("取消原因", ""),
        "actual_return": {
            "实际返站组": release.get("实际返站组", ""),
            "返站凭据": release.get("返站凭据", ""),
            "到站时间": (handover or {}).get("到站时间", ""),
            "交接记录": (handover or {}).get("转交记录", []),
        },
        "executed": release.get("status") == "已放归",
    }


def handover_detail(handover_id: int) -> dict[str, Any] | None:
    handover = store.find(MODULE_HANDOVER, handover_id)
    if handover is None:
        return None
    release = store.find(MODULE_RELEASE, int(handover.get("放归ID", 0)))
    readmit = next(
        (r for r in store.rows(MODULE_READMIT) if int(r.get("交接ID", 0)) == handover_id),
        None,
    )
    return {
        "handover": handover,
        "release": release,
        "readmit": readmit,
        "eligible_groups": [handover.get("原运输组", ""), handover.get("站内运输组", "")],
        "current_group": handover.get("返站组") or "",
        "custody_group": handover.get("当前持有组", ""),
        "cancel_reason": handover.get("撤销原因", ""),
    }


# ─────────────────────── 医生：再收治回执 ───────────────────────

def submit_readmit(
    *,
    rescue_record_id: int,
    release_id: int,
    symptoms: str,
    doctor: str,
) -> tuple[bool, str, dict[str, Any] | None]:
    symptoms = str(symptoms or "").strip()
    doctor = str(doctor or "").strip()
    if not symptoms:
        return False, "请填写本次再收治的新症状", None
    if not doctor:
        return False, "请填写值班医生", None

    with store.edit(
        "rescue_record", MODULE_RELEASE, MODULE_HANDOVER, MODULE_READMIT
    ):
        original = store.find("rescue_record", rescue_record_id)
        if original is None:
            return False, f"救护记录 {rescue_record_id} 不存在", None
        release = store.find(MODULE_RELEASE, release_id)
        if release is None:
            return False, f"放归处置 {release_id} 不存在", None
        if int(release.get("救护记录ID", 0)) != rescue_record_id:
            return False, "该放归处置不属于选中的救护记录，请核对后再提交", None
        if release.get("status") not in ACTIVE_RELEASE_STATUS:
            return False, f"放归处置当前状态为「{release.get('status')}」，已不生效，无需再收治", None

        animal = str(release.get("救护对象", ""))
        if _active_admission(animal):
            return False, "该动物已有生效中的收治处置，不能重复提交再收治", None
        if any(r.get("状态") in ACTIVE_ADMISSION_STATUS for r in _readmit_rows(animal)):
            return False, "该动物已有待处理的再收治回执，不能重复提交", None

        rescue_rows = store.rows("rescue_record")
        new_rescue_id = _next_id(rescue_rows)
        new_rescue = {
            "id": new_rescue_id,
            "status": "再收治中",
            "pending": True,
            "abnormal": True,
            "救护对象": animal,
            "发现地点": original.get("发现地点", ""),
            "伤病情況": symptoms,
            "救护措施": "",
            "康复状态": "再收治中",
            "救护人": doctor,
            "救护日期": datetime.now().strftime("%Y-%m-%d"),
            "收治类型": "再收治",
            "原救护记录ID": rescue_record_id,
            "关联放归ID": release_id,
            "备注说明": f"值班医生{doctor}核实旧伤复发，由放归处置 {release_id} 转返站再收治",
        }
        rescue_rows.append(new_rescue)

        reason = f"值班医生{doctor}核实旧伤复发：{symptoms}。撤销原定放归，动物返站再收治。"

        # 旧放归立即失效，但保留接领、去向等第一次准备的真实记录。
        release["status"] = "未执行"
        release["pending"] = True
        release["abnormal"] = True
        release["取消原因"] = reason
        release["撤销时间"] = _now()

        handover = next(
            (r for r in store.rows(MODULE_HANDOVER)
             if int(r.get("放归ID", 0)) == release_id),
            None,
        )
        if handover is None:
            # 新的放归申请尚未派运输组时，也要生成一张交接单承接本次撤销。
            handover_rows = store.rows(MODULE_HANDOVER)
            handover = {
                "id": _next_id(handover_rows),
                "status": "待接运",
                "pending": True,
                "abnormal": False,
                "放归ID": release_id,
                "救护对象": animal,
                "交接点": release.get("交接点", ""),
                "原运输组": release.get("原运输组", ORIGINAL_GROUP_FALLBACK),
                "站内运输组": STATION_GROUP,
                "当前持有组": release.get("原运输组", ORIGINAL_GROUP_FALLBACK),
                "返站组": "",
                "撤销原因": "",
                "接运受理": [],
                "转交记录": [],
                "返站行程": "",
                "到站时间": "",
                "运送凭据": "",
                "收治凭据": "",
                "接收人": "",
                "创建时间": _now(),
            }
            handover_rows.append(handover)
        handover["status"] = "放归已撤销"
        handover["pending"] = True
        handover["abnormal"] = True
        handover["撤销原因"] = reason
        handover["撤销时间"] = _now()

        readmit_rows = store.rows(MODULE_READMIT)
        readmit = {
            "id": _next_id(readmit_rows),
            "status": "待返站接运",
            "pending": True,
            "abnormal": False,
            "原救护记录ID": rescue_record_id,
            "再收治记录ID": new_rescue_id,
            "救护对象": animal,
            "新症状": symptoms,
            "值班医生": doctor,
            "放归ID": release_id,
            "交接ID": int(handover["id"]),
            "状态": "待返站接运",
            "撤销原因": reason,
            "提交时间": _now(),
        }
        readmit_rows.append(readmit)

        # 不变量：任何时点同一只动物不能同时存在生效的放归与收治处置。
        if _active_release(animal) and _active_admission(animal):
            raise RuntimeError("放归与收治处置同时生效，事务回滚")

        return True, "再收治回执已提交，原放归已撤销，请运输组办理返站接运", {
            "rescue_record": new_rescue,
            "readmit": readmit,
            "release": release,
            "handover": handover,
        }


# ─────────────────────── 运输：接运 / 转交 / 返站 ───────────────────────

def _find_request(records: list[dict[str, Any]], request_id: str) -> dict[str, Any] | None:
    return next((r for r in records if r.get("request_id") == request_id), None)


def confirm_pickup(
    handover_id: int, *, group: str, request_id: str
) -> tuple[bool, str, dict[str, Any] | None]:
    group = str(group or "").strip()
    request_id = str(request_id or "").strip()
    if not request_id:
        return False, "缺少确认请求号，无法保证重试幂等", None
    with store.edit(MODULE_HANDOVER, MODULE_READMIT, MODULE_RELEASE):
        handover = store.find(MODULE_HANDOVER, handover_id)
        if handover is None:
            return False, f"运输交接 {handover_id} 不存在", None

        records = handover.setdefault("接运受理", [])
        seen = _find_request(records, request_id)
        if seen is not None:
            # 同一请求号重试：原样返回第一次的办理结果。
            data = {"handover_id": handover_id, **seen.get("data", {})}
            return bool(seen.get("accepted")), str(seen.get("message", "")), data

        candidates = [handover.get("原运输组", ""), handover.get("站内运输组", "")]
        if group not in candidates:
            return False, f"「{group}」不具备该交接点的返站接运资格", None
        if not handover.get("撤销原因"):
            return False, "原放归尚未撤销，运输组不能按返站接运办理，更不能按原去向送往放归点", None
        if handover.get("status") not in ("放归已撤销", "返站接运已确认"):
            return False, "当前交接不在可接运状态，不能重复确认", None

        winner = handover.get("返站组", "")
        if winner:
            if winner == group:
                receipt = next(
                    (r.get("受理号", "") for r in records
                     if r.get("accepted") and r.get("group") == winner), "")
                message = f"「{group}」的接运已受理，可继续办理返站"
                records.append({
                    "request_id": request_id,
                    "group": group,
                    "accepted": True,
                    "message": message,
                    "受理号": receipt,
                    "time": _now(),
                    "data": {
                        "返站组": winner,
                        "当前持有组": handover.get("当前持有组", ""),
                        "受理号": receipt,
                    },
                })
                return True, message, {
                    "handover_id": handover_id,
                    "返站组": winner,
                    "当前持有组": handover.get("当前持有组", ""),
                    "受理号": receipt,
                }
            message = (
                f"接运已由「{winner}」组受理，当前只有「{winner}」可以继续送达，"
                "本组请求未受理"
            )
            records.append({
                "request_id": request_id,
                "group": group,
                "accepted": False,
                "message": message,
                "time": _now(),
                "data": {
                    "返站组": winner,
                    "当前持有组": handover.get("当前持有组", ""),
                    "受理号": next(
                        (r.get("受理号", "") for r in records
                         if r.get("accepted") and r.get("group") == winner), ""),
                },
            })
            return False, message, {
                "handover_id": handover_id,
                "返站组": winner,
                "当前持有组": handover.get("当前持有组", ""),
            }

        receipt = f"PICK-{handover_id}-{len([r for r in records if r.get('accepted')]) + 1}"
        handover["返站组"] = group
        handover["status"] = "返站接运已确认"
        handover["接运确认时间"] = _now()
        handover["pending"] = True
        data = {
            "返站组": group,
            "当前持有组": handover.get("当前持有组", ""),
            "受理号": receipt,
            "状态": handover["status"],
        }
        message = f"「{group}」接运确认已受理，可由该组继续送达返站"
        records.append({
            "request_id": request_id,
            "group": group,
            "accepted": True,
            "message": message,
            "受理号": receipt,
            "time": _now(),
            "data": data,
        })
        return True, message, {"handover_id": handover_id, **data}


def transfer_custody(
    handover_id: int,
    *,
    from_group: str,
    to_group: str,
    note: str,
    request_id: str,
) -> tuple[bool, str, dict[str, Any] | None]:
    from_group = str(from_group or "").strip()
    to_group = str(to_group or "").strip()
    request_id = str(request_id or "").strip()
    if not request_id:
        return False, "缺少交接请求号，无法保证重试幂等", None
    with store.edit(MODULE_HANDOVER):
        handover = store.find(MODULE_HANDOVER, handover_id)
        if handover is None:
            return False, f"运输交接 {handover_id} 不存在", None
        records = handover.setdefault("转交记录", [])
        seen = _find_request(records, request_id)
        if seen is not None:
            return bool(seen.get("accepted")), str(seen.get("message", "")), seen.get("data")
        if not handover.get("返站组"):
            return False, "尚未确认返站接运组，不能转交动物", None
        if handover.get("返站组") == handover.get("原运输组"):
            return False, "原运输组接运时无需转交动物，可直接确认返站行程", None
        if to_group != handover.get("返站组"):
            return False, f"只能转交给当前返站组「{handover.get('返站组')}」", None
        if from_group != handover.get("当前持有组"):
            return False, f"「{from_group}」当前并未持有该动物，不能办理交出", None
        if from_group != handover.get("原运输组"):
            return False, "动物已不在原运输组，不能重复转交", None
        record = {
            "request_id": request_id,
            "from": from_group,
            "to": to_group,
            "note": str(note or "").strip(),
            "accepted": True,
            "message": f"{from_group}已将动物交予{to_group}",
            "time": _now(),
        }
        records.append(record)
        handover["当前持有组"] = to_group
        handover["转交时间"] = record["time"]
        return True, record["message"], {"handover_id": handover_id, "当前持有组": to_group}


def confirm_return_trip(
    handover_id: int, *, group: str, itinerary: str, request_id: str = ""
) -> tuple[bool, str, dict[str, Any] | None]:
    group = str(group or "").strip()
    itinerary = str(itinerary or "").strip()
    with store.edit(MODULE_HANDOVER):
        handover = store.find(MODULE_HANDOVER, handover_id)
        if handover is None:
            return False, f"运输交接 {handover_id} 不存在", None
        if not handover.get("返站组"):
            return False, "尚未确认返站接运组，不能确认返站行程", None
        if group != handover.get("返站组"):
            return False, f"只有当前返站组「{handover.get('返站组')}」可以确认返站行程", None
        if handover.get("status") == "返站途中" and handover.get("返站行程"):
            return True, "返站行程已确认，可继续登记到站", {
                "handover_id": handover_id,
                "返站组": group,
                "返站行程": handover.get("返站行程", ""),
            }
        if handover.get("status") != "返站接运已确认":
            return False, f"交接当前状态为「{handover.get('status')}」，不能确认返站行程", None
        if not itinerary:
            return False, "请填写返站行程后再确认", None
        if group != handover.get("当前持有组"):
            return False, "新接运组尚未从原运输组接过动物，请先办理动物交接", None
        handover["返站行程"] = itinerary
        handover["返站行程确认时间"] = _now()
        handover["status"] = "返站途中"
        return True, f"「{group}」返站行程已确认", {
            "handover_id": handover_id,
            "返站组": group,
            "返站行程": itinerary,
            "状态": "返站途中",
        }


def register_arrival(
    handover_id: int, *, group: str, credential: str = "", request_id: str = ""
) -> tuple[bool, str, dict[str, Any] | None]:
    group = str(group or "").strip()
    with store.edit(MODULE_HANDOVER, MODULE_RELEASE, MODULE_READMIT):
        handover = store.find(MODULE_HANDOVER, handover_id)
        if handover is None:
            return False, f"运输交接 {handover_id} 不存在", None
        if handover.get("status") == "已到站" or handover.get("运送凭据"):
            if group == handover.get("返站组"):
                return True, "到站已登记，可凭运送凭据办理站内收治", {
                    "handover_id": handover_id,
                    "返站组": handover.get("返站组", ""),
                    "运送凭据": handover.get("运送凭据", ""),
                }
            return False, f"到站已由「{handover.get('返站组')}」登记", None
        if group != handover.get("返站组"):
            return False, "只有当前返站组可以登记送达", None
        if handover.get("status") != "返站途中":
            return False, "返站行程尚未确认，动物尚未实际到站，不能登记送达", None
        receipt = str(credential or "").strip() or (
            f"RTN-{handover_id}-{datetime.now().strftime('%H%M%S')}"
        )
        handover["运送凭据"] = receipt
        handover["到站时间"] = _now()
        handover["status"] = "已到站"
        handover["pending"] = True

        # 实际返站信息回写到旧放归，旧放归仍保持“未执行”。
        release = store.find(MODULE_RELEASE, int(handover.get("放归ID", 0)))
        if release is not None:
            release["实际返站组"] = group
            release["返站凭据"] = receipt
            release["实际返站时间"] = handover["到站时间"]
        return True, f"「{group}」到站已登记，运送凭据 {receipt}", {
            "handover_id": handover_id,
            "返站组": group,
            "运送凭据": receipt,
            "状态": "已到站",
        }


def confirm_admission(
    handover_id: int, *, receiver: str, credential: str, request_id: str = ""
) -> tuple[bool, str, dict[str, Any] | None]:
    receiver = str(receiver or "").strip()
    credential = str(credential or "").strip()
    if not receiver:
        return False, "请填写站内接收人员", None
    with store.edit(MODULE_HANDOVER, MODULE_RELEASE, MODULE_READMIT, "rescue_record"):
        handover = store.find(MODULE_HANDOVER, handover_id)
        if handover is None:
            return False, f"运输交接 {handover_id} 不存在", None
        if handover.get("status") == "已收治":
            return True, "站内收治已确认", {
                "handover_id": handover_id,
                "收治凭据": handover.get("收治凭据", ""),
            }
        if handover.get("status") != "已到站":
            return False, "运输组尚未登记到站，不能确认收治", None
        if not credential:
            return False, "必须凭实际返站组的运送凭据确认收治", None
        if credential != handover.get("运送凭据"):
            return False, "运送凭据与实际返站组登记的不一致，不能确认收治", None

        handover["收治凭据"] = f"ADM-{handover_id}-{datetime.now().strftime('%H%M%S')}"
        handover["接收人"] = receiver
        handover["收治时间"] = _now()
        handover["status"] = "已收治"

        readmit = next(
            (r for r in store.rows(MODULE_READMIT)
             if int(r.get("交接ID", 0)) == handover_id),
            None,
        )
        if readmit is not None:
            readmit["状态"] = "已收治"
            readmit["收治时间"] = handover["收治时间"]
            readmit["接收人"] = receiver
            readmit["收治凭据"] = handover["收治凭据"]
            new_rescue = store.find("rescue_record", int(readmit.get("再收治记录ID", 0)))
            if new_rescue is not None:
                # 返站收治后仍在本轮再收治流程里，等实验班复核后再转为已康复。
                new_rescue["status"] = "再收治中"
                new_rescue["pending"] = True
                new_rescue["abnormal"] = True

        release = store.find(MODULE_RELEASE, int(handover.get("放归ID", 0)))
        if release is not None:
            # 旧放归保持“未执行”，不能因为收治而改成已放归。
            release["status"] = "未执行"
            release["pending"] = True
            release["实际返站组"] = handover.get("返站组", release.get("实际返站组", ""))
            release["返站凭据"] = handover.get("运送凭据", release.get("返站凭据", ""))

        animal = str(handover.get("救护对象", ""))
        if _active_release(animal) and _active_admission(animal):
            raise RuntimeError("放归与收治处置同时生效，事务回滚")

        return True, f"{receiver}已凭运送凭据确认收治", {
            "handover_id": handover_id,
            "收治凭据": handover["收治凭据"],
            "接收人": receiver,
            "旧放归状态": (release or {}).get("status", ""),
        }


def confirm_release_delivery(
    handover_id: int, *, group: str = ""
) -> tuple[bool, str, dict[str, Any] | None]:
    """运输组尝试按原放归去向把动物送往放归点。

    一旦医生提交再收治撤销了原放归，这个动作就必须被拒绝，
    即便运输人员手里还开着撤销前的交接单。
    """
    with store.edit(MODULE_HANDOVER, MODULE_RELEASE):
        handover = store.find(MODULE_HANDOVER, handover_id)
        if handover is None:
            return False, f"运输交接 {handover_id} 不存在", None
        release = store.find(MODULE_RELEASE, int(handover.get("放归ID", 0)))
        reason = handover.get("撤销原因") or (release or {}).get("取消原因", "")
        if reason:
            return False, (
                "原放归已被撤销，不能按原去向把动物送往放归点；"
                f"撤销原因：{reason}。请办理返站接运"
            ), {"handover_id": handover_id, "撤销原因": reason}
        if release is None or release.get("status") not in ACTIVE_RELEASE_STATUS:
            return False, "原放归当前不生效，不能按原去向送达", None
        if group and group not in (
            handover.get("原运输组", ""), handover.get("站内运输组", "")
        ):
            return False, f"「{group}」不具备该交接点的运输资格", None
        return True, "放归去向仍生效，可按原计划送往放归点", {
            "handover_id": handover_id,
            "放归去向": release.get("放归去向", ""),
        }


# ─────────────────────── 实验班：康复复核 ───────────────────────

def _resolve_recheck_target(animal: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """从遗传样本对应的个体，定位本次真正要复核的再收治记录。"""
    candidates = [
        r for r in _readmit_rows(animal)
        if r.get("状态") in ("已收治", "复核康复")
    ]
    target = max(candidates, key=lambda r: int(r.get("id", 0)), default=None)
    if target is None:
        return None, None
    rescue = store.find("rescue_record", int(target.get("再收治记录ID", 0)))
    return target, rescue


def recheck_context(sample_code: str) -> tuple[bool, str, dict[str, Any] | None]:
    sample_code = str(sample_code or "").strip()
    sample = next(
        (r for r in store.rows("genetic_sample") if r.get("样本编号") == sample_code),
        None,
    )
    if sample is None:
        return False, f"遗传样本「{sample_code}」不存在", None
    animal = str(sample.get("来源个体", ""))
    readmit, target_rescue = _resolve_recheck_target(animal)
    if readmit is None or target_rescue is None:
        return False, "该遗传样本对应的个体当前没有已返站收治的再收治记录，无需复核", {
            "sample": sample,
            "animal": animal,
            "target_rescue": None,
        }
    handover = store.find(MODULE_HANDOVER, int(readmit.get("交接ID", 0)))
    original_release = store.find(MODULE_RELEASE, int(readmit.get("放归ID", 0)))
    return True, "已定位本次需要复核的再收治救护记录", {
        "sample": sample,
        "animal": animal,
        "target_rescue_id": int(target_rescue["id"]),
        "target_rescue": target_rescue,
        "readmit": readmit,
        "handover": handover,
        "old_release": original_release,
        "old_rescue_records": [
            r for r in _rescue_rows(animal) if int(r["id"]) != int(target_rescue["id"])
        ],
        "sample_original_rescue": recheck_original_sample_rescue(sample),
        "existing_rechecks": _recheck_rows(animal),
        "released": _active_release(animal) is not None,
    }


def recheck_original_sample_rescue(sample: dict[str, Any]) -> str:
    note = str(sample.get("备注说明", ""))
    for prefix in ("来源于救护记录", "来源于rescue#", "来源于 rescue#"):
        if prefix in note:
            return note
    return note


def register_recheck(
    *, sample_code: str, reviewer: str, result: str, note: str = ""
) -> tuple[bool, str, dict[str, Any] | None]:
    reviewer = str(reviewer or "").strip()
    result = str(result or "").strip()
    if not reviewer:
        return False, "请填写复核人（实验班）", None
    if result not in ("完全康复", "未完全康复"):
        return False, "复核结果只能为「完全康复」或「未完全康复」", None
    with store.edit(MODULE_RECHECK, MODULE_READMIT, "rescue_record", MODULE_RELEASE):
        ok, message, context = recheck_context(sample_code)
        if not ok or not context or not context.get("target_rescue"):
            return False, message, None
        readmit = context["readmit"]
        target_rescue = context["target_rescue"]
        animal = context["animal"]

        if readmit.get("状态") == "复核康复":
            existing = [
                r for r in _recheck_rows(animal)
                if int(r.get("再收治ID", 0)) == int(readmit["id"])
            ]
            if existing:
                return True, "本次康复复核已登记，可直接用于放归申请", {
                    "recheck": existing[-1],
                    "target_rescue": target_rescue,
                }
        if _active_release(animal):
            return False, "该动物仍存在生效中的放归处置，不能登记复核康复", None

        rows = store.rows(MODULE_RECHECK)
        recheck = {
            "id": _next_id(rows),
            "status": "已完成",
            "pending": False,
            "abnormal": result != "完全康复",
            "样本编号": context["sample"]["样本编号"],
            "来源个体": animal,
            "复核救护记录ID": int(target_rescue["id"]),
            "原救护记录ID": int(readmit.get("原救护记录ID", 0)),
            "再收治ID": int(readmit["id"]),
            "复核结果": result,
            "复核人": reviewer,
            "复核时间": _now(),
            "复核说明": str(note or "").strip(),
            "原始样本来源": recheck_original_sample_rescue(context["sample"]),
        }
        rows.append(recheck)

        if result == "完全康复":
            readmit["状态"] = "复核康复"
            readmit["复核ID"] = recheck["id"]
            readmit["复核时间"] = recheck["复核时间"]
            target_rescue["康复状态"] = "完全康复"
            target_rescue["status"] = "已康复"
            target_rescue["pending"] = False
            target_rescue["abnormal"] = False
        else:
            readmit["复核ID"] = recheck["id"]
            target_rescue["康复状态"] = "未完全康复"
            target_rescue["status"] = "救护中"
            target_rescue["pending"] = True
            target_rescue["abnormal"] = True

        # 样本只读：保留原采集个体和旧救护记录，不被本次复核改写。
        return True, (
            "本次康复复核已登记，可用于新的放归申请"
            if result == "完全康复"
            else "复核结果为未完全康复，继续收治"
        ), {"recheck": recheck, "target_rescue": target_rescue, "readmit": readmit}


# ─────────────────────── 医生：新的放归申请 ───────────────────────

def apply_release(
    *,
    rescue_record_id: int,
    recheck_id: int,
    destination: str,
    original_group: str,
    handover_point: str,
    applicant: str,
) -> tuple[bool, str, dict[str, Any] | None]:
    destination = str(destination or "").strip()
    applicant = str(applicant or "").strip()
    if not destination:
        return False, "请填写放归去向", None
    if not applicant:
        return False, "请填写申请医生", None
    with store.edit(MODULE_RELEASE, MODULE_RECHECK, MODULE_READMIT, "rescue_record", MODULE_HANDOVER):
        recheck = store.find(MODULE_RECHECK, recheck_id)
        if recheck is None:
            return False, f"康复复核 {recheck_id} 不存在", None
        if recheck.get("复核结果") != "完全康复":
            return False, "本次复核结果不是「完全康复」，不能据此申请放归", None
        if int(recheck.get("复核救护记录ID", 0)) != rescue_record_id:
            return False, "所选救护记录与本次复核指向的再收治记录不一致，请使用本次复核对应的记录", None
        rescue = store.find("rescue_record", rescue_record_id)
        if rescue is None:
            return False, f"救护记录 {rescue_record_id} 不存在", None
        animal = str(rescue.get("救护对象", ""))

        readmit = store.find(MODULE_READMIT, int(recheck.get("再收治ID", 0)))
        if readmit is None:
            return False, "复核对应的再收治回执不存在", None
        if readmit.get("状态") != "复核康复":
            return False, "本次再收治尚未完成康复复核，不能申请放归", None
        if _active_admission(animal):
            return False, "该动物仍有生效中的收治处置，不能同时申请放归", None
        active = _active_release(animal)
        if active is not None:
            return False, f"该动物已有生效中的放归处置（{active.get('status')}），不能重复申请", None

        old_release = store.find(MODULE_RELEASE, int(readmit.get("放归ID", 0)))
        rows = store.rows(MODULE_RELEASE)
        release = {
            "id": _next_id(rows),
            "status": "待放归",
            "pending": True,
            "abnormal": False,
            "救护记录ID": rescue_record_id,
            "救护对象": animal,
            "放归去向": destination,
            "原运输组": str(original_group or ORIGINAL_GROUP_FALLBACK).strip(),
            "站内运输组": STATION_GROUP,
            "交接点": str(handover_point or "").strip(),
            "接领人": "",
            "接领时间": "",
            "复核ID": recheck_id,
            "原始放归ID": int(old_release["id"]) if old_release else "",
            "取消原因": "",
            "撤销时间": "",
            "实际返站组": "",
            "返站凭据": "",
            "创建时间": _now(),
            "备注说明": f"医生{applicant}依据康复复核 {recheck_id} 重新申请放归；首次准备结果保留在旧放归",
        }
        rows.append(release)
        return True, "新的放归申请已提交，并已关联本次康复复核", {
            "release": release,
            "recheck": recheck,
            "old_release": old_release,
        }
