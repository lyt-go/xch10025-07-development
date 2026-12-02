"""救护记录领域服务：L2链起点(救护→遗传样本→种群普查)。受伤个体必须采集遗传样本后才可记录康复。
跨模块约束：救护对象→species_register(物种名称)。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class RescueRecordService(BaseModuleService):
    MODULE = "rescue_record"
    ENTITY = "救护档案"
    LIST_FIELDS = ["救护对象", "发现地点", "伤病情況", "救护措施", "康复状态", "救护人", "救护日期", "备注说明"]
    REQUIRED_FIELDS = ["救护对象", "发现地点", "伤病情況"]
    STATUS_ORDER = ["待救护", "救护中", "再收治中", "已康复", "已放归"]
    ACTION_RULES = {"开始救护": "救护中", "记录康复": "已康复", "确认放归": "已放归"}
    NEGATIVE_ACTIONS = []

    ACTION_HOLD = {
        "action": "记录康复",
        "source": "genetic_sample",
        "match_field": "来源个体",
        "source_status": "待采集",
        "message": "救护对象的遗传样本尚未采集，请先完成遗传采样后再记录康复",
    }

    def _run_action(self, entry_id: int, action: str):
        entry = self.get_entry(entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

        animal = str(entry.get("救护对象", ""))

        if action == "开始救护":
            if not entry.get("救护日期"):
                return None, "请先填写救护日期"

        if action == "记录康复":
            if entry.get("收治类型") == "再收治" and entry.get("康复状态") != "完全康复":
                return None, (
                    "再收治记录不能直接填写康复，请由实验班凭遗传样本完成本次康复复核"
                )
            if not entry.get("救护措施"):
                return None, "请先填写救护措施"
            if str(entry.get("康复状态", "")) == "危重":
                return None, "救护对象状态为「危重」，请确认生命体征稳定后再记录康复"
            # 检查物种是否已登记
            animal_name = animal.split("#")[0].strip() if "#" in animal else animal
            species_rows = self.find_module_entities("species_register", "物种名称", animal_name)
            if not species_rows:
                return None, f"救护对象物种「{animal_name}」未在物种登记中找到，请先登记该物种"

        if action == "确认放归":
            if str(entry.get("康复状态", "")) != "完全康复":
                return None, "确认放归前康复状态必须为「完全康复」"
            animal_name = animal.split("#")[0].strip() if "#" in animal else animal
            genetic_rows = store.rows("genetic_sample")
            has_sample = any(r for r in genetic_rows
                             if animal_name in str(r.get("来源个体", ""))
                             and r.get("status") in ("已入库", "已送检"))
            if not has_sample:
                return None, "未找到该个体的遗传样本入库记录，放归前请确认遗传采样已完成并存档"

            # 再收治过的个体：以前的“完全康复”记录不能直接再次用于放归，
            # 必须由实验班针对本次再收治登记过康复复核。
            from app.services import rescue_flow

            animal_key = str(entry.get("救护对象", ""))
            readmits = [
                r for r in store.rows(rescue_flow.MODULE_READMIT)
                if r.get("救护对象") == animal_key
            ]
            if readmits:
                current = next(
                    (r for r in readmits
                     if int(r.get("再收治记录ID", 0)) == int(entry_id)),
                    None,
                )
                if current is None:
                    return None, (
                        "该个体经历过再收治，旧救护记录的康复结果不能再次用于放归，"
                        "请使用本次再收治记录并完成康复复核"
                    )
                if current.get("状态") != "复核康复":
                    return None, "本次再收治尚未完成康复复核，不能确认放归"
                recheck = store.find(
                    rescue_flow.MODULE_RECHECK, int(current.get("复核ID", 0)))
                if recheck is None or recheck.get("复核结果") != "完全康复":
                    return None, "缺乏本次再收治的康复复核结果，不能确认放归"
                pending_release = next(
                    (r for r in store.rows(rescue_flow.MODULE_RELEASE)
                     if int(r.get("救护记录ID", 0)) == int(entry_id)
                     and r.get("status") in ("待放归", "待接领", "运输交接中")),
                    None,
                )
                if pending_release is None:
                    return None, "请先在救护详情页提交基于本次复核的放归申请"

        entry["status"] = target
        if action == "记录康复":
            entry["pending"] = False
        entry["abnormal"] = False
        return entry, f"{self.ENTITY}已{action}"

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [f for f in self.REQUIRED_FIELDS if not str(values.get(f, "")).strip()]
        if missing:
            return None, missing
        rows = store.rows(self.MODULE)
        entry = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, []