#!/usr/bin/env python3
"""
Дискретно-событийный имитационный симулятор модели Arena
для Android-приложения «Исторический справочник автомобильного концерна Volkswagen».
Вариант 4 — дисциплина ЯСИМ (ДонНТУ).
"""

from __future__ import annotations

import heapq
import json
import math
import os
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Вспомогательные статистические структуры
# ---------------------------------------------------------------------------

class Tally:
    def __init__(self) -> None:
        self.count = 0
        self.total = 0.0
        self.min_val = math.inf
        self.max_val = -math.inf

    def record(self, val: float) -> None:
        self.count += 1
        self.total += val
        if val < self.min_val:
            self.min_val = val
        if val > self.max_val:
            self.max_val = val

    def summary(self) -> Dict[str, float]:
        if self.count == 0:
            return {"count": 0, "avg": 0.0, "min": 0.0, "max": 0.0, "total": 0.0}
        return {
            "count": self.count,
            "avg": round(self.total / self.count, 8),
            "min": round(self.min_val, 4),
            "max": round(self.max_val, 4),
            "total": round(self.total, 4),
        }


class TimePersistent:
    def __init__(self, initial: float = 0.0) -> None:
        self.last_t = 0.0
        self.cur_val = initial
        self.area = 0.0
        self.min_val = initial
        self.max_val = initial

    def update(self, t: float, new_val: float) -> None:
        dt = max(0.0, t - self.last_t)
        self.area += self.cur_val * dt
        self.last_t = t
        self.cur_val = new_val
        if new_val < self.min_val:
            self.min_val = new_val
        if new_val > self.max_val:
            self.max_val = new_val

    def finalize(self, end_t: float) -> Dict[str, float]:
        self.update(end_t, self.cur_val)
        avg = self.area / end_t if end_t > 0 else 0.0
        return {
            "avg": round(avg, 4),
            "min": round(self.min_val, 4),
            "max": round(self.max_val, 4),
            "end": round(self.cur_val, 4),
        }


# ---------------------------------------------------------------------------
# Модули данных Arena: Entity, Queue, Resource, Schedule, Set, Variable
# ---------------------------------------------------------------------------

ENTITY_SPECS = {
    "UserQuery": {
        "name_ru": "Запрос читателя",
        "picture": "Picture.Report",
        "holding_cost_hr": 12.0,
        "init_va": 0.50,
        "init_nva": 0.00,
    },
    "AdminCRUD": {
        "name_ru": "Команда редактора CRUD",
        "picture": "Picture.Document",
        "holding_cost_hr": 20.0,
        "init_va": 1.00,
        "init_nva": 0.00,
    },
    "SyncPacket": {
        "name_ru": "Пакет синхронизации",
        "picture": "Picture.Blue Ball",
        "holding_cost_hr": 8.0,
        "init_va": 0.20,
        "init_nva": 0.00,
    },
    "AuditLog": {
        "name_ru": "Событие аудита",
        "picture": "Picture.Yellow Page",
        "holding_cost_hr": 2.0,
        "init_va": 0.00,
        "init_nva": 0.05,
    },
}


@dataclass
class Entity:
    eid: int
    etype: str
    created_at: float
    priority: float
    payload_kb: float
    session_ttl: float
    req_class: float
    picture: str
    va_cost: float = 0.0
    nva_cost: float = 0.0
    wait_cost: float = 0.0
    wait_time: float = 0.0
    va_time: float = 0.0
    nva_time: float = 0.0
    ui_start: float = 0.0
    mobile_seized: bool = False
    is_audit_copy: bool = False


class SimQueue:
    def __init__(self, name: str, rule: str = "FIFO") -> None:
        self.name = name
        self.rule = rule  # FIFO | LOWEST_PRIORITY
        self.items: List[Tuple[float, float, Entity, Callable[[float, Entity], None]]] = []
        self.length_stat = TimePersistent(0.0)
        self.wait_tally = Tally()

    def push(self, t: float, entity: Entity, callback: Callable[[float, Entity], None]) -> None:
        self.items.append((entity.priority, t, entity, callback))
        self.length_stat.update(t, len(self.items))

    def pop(self, t: float) -> Optional[Tuple[Entity, float, Callable[[float, Entity], None]]]:
        if not self.items:
            return None
        if self.rule == "LOWEST_PRIORITY":
            best_idx = min(range(len(self.items)), key=lambda i: (self.items[i][0], self.items[i][1]))
            _, enq_t, ent, cb = self.items.pop(best_idx)
        else:
            _, enq_t, ent, cb = self.items.pop(0)
        wait_dt = max(0.0, t - enq_t)
        self.wait_tally.record(wait_dt)
        ent.wait_time += wait_dt
        self.length_stat.update(t, len(self.items))
        return ent, wait_dt, cb


class SimResource:
    def __init__(
        self,
        name: str,
        capacity: int,
        busy_hr: float,
        idle_hr: float,
        per_use: float,
        queue: SimQueue,
        schedule_type: str = "Fixed Capacity",
    ) -> None:
        self.name = name
        self.capacity = capacity
        self.busy_hr = busy_hr
        self.idle_hr = idle_hr
        self.per_use = per_use
        self.queue = queue
        self.schedule_type = schedule_type
        self.busy_count = 0
        self.busy_area = TimePersistent(0.0)
        self.uses = 0

    def can_seize(self) -> bool:
        return self.busy_count < self.capacity

    def seize(self, t: float, ent: Entity, callback: Callable[[float, Entity], None]) -> None:
        if self.can_seize():
            self.queue.wait_tally.record(0.0)
            self.busy_count += 1
            self.uses += 1
            self.busy_area.update(t, self.busy_count)
            callback(t, ent)
        else:
            self.queue.push(t, ent, callback)

    def release(self, t: float, sim: "VWArenaSimulator") -> None:
        if self.busy_count > 0:
            self.busy_count -= 1
            self.busy_area.update(t, self.busy_count)
        if self.queue.items and self.can_seize():
            res = self.queue.pop(t)
            if res is not None:
                next_ent, wait_dt, cb = res
                holding_hr = ENTITY_SPECS[next_ent.etype]["holding_cost_hr"]
                next_ent.wait_cost += (wait_dt / 3600.0) * holding_hr
                self.busy_count += 1
                self.uses += 1
                self.busy_area.update(t, self.busy_count)
                cb(t, next_ent)

    def summary(self, end_t: float) -> Dict[str, Any]:
        stat = self.busy_area.finalize(end_t)
        avg_busy = stat["avg"]
        util = avg_busy / self.capacity if self.capacity > 0 else 0.0
        busy_hours = (avg_busy * end_t) / 3600.0
        idle_hours = max(0.0, (self.capacity - avg_busy) * end_t / 3600.0)
        busy_cost = busy_hours * self.busy_hr
        idle_cost = idle_hours * self.idle_hr
        usage_cost = self.uses * self.per_use
        return {
            "capacity": self.capacity,
            "schedule_type": self.schedule_type,
            "utilization": round(util, 4),
            "utilization_pct": round(util * 100.0, 2),
            "min_pct": round(stat["min"]*100/self.capacity,2),
            "max_pct": round(stat["max"]*100/self.capacity,2),
            "avg_busy": round(avg_busy, 4),
            "uses": self.uses,
            "busy_cost": round(busy_cost, 2),
            "idle_cost": round(idle_cost, 2),
            "usage_cost": round(usage_cost, 2),
            "total_cost": round(busy_cost + idle_cost + usage_cost, 2),
        }


# ---------------------------------------------------------------------------
# Основной класс симулятора
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapacitySchedule:
    """One Capacity row for the run. No shift pattern is assumed."""
    name: str
    duration_sec: float
    value: int

    def at(self, t: float) -> int:
        if not 0 <= t <= self.duration_sec or self.value < 1:
            raise ValueError("Invalid time or capacity")
        return self.value


class ScheduledResource(SimResource):
    def __init__(self, plan, queue):
        self.plan = plan
        super().__init__("SearchEngine", plan.at(0), 60., 20., .50, queue, "Based on Schedule")

    def seize(self, t, ent, callback):
        self.capacity = self.plan.at(t)
        super().seize(t, ent, callback)

    def summary(self, end_t):
        return {**super().summary(end_t), "schedule": {**vars(self.plan), "type":"Capacity", "units":"Seconds"}}


@dataclass
class Member:
    name: str
    owner: Optional[int] = None
    since: float = 0.
    busy_sec: float = 0.
    uses: int = 0


class ResourceSet(SimResource):
    """One shared priority queue. Reserve a free single-capacity member at service start."""
    def __init__(self, count, queue):
        if count < 1:
            raise ValueError("Empty DBPool")
        self.members = [Member(f"DB{i+1}") for i in range(count)]
        self.cursor = 0
        super().__init__("DBServer", len(self.members), 75., 25., .60, queue, "Set")

    def can_seize(self):
        return any(m.owner is None for m in self.members)

    def seize(self, t, ent, callback):
        def reserve(now, job):
            for offset in range(len(self.members)):
                i = (self.cursor + offset) % len(self.members)
                member = self.members[i]
                if member.owner is None:
                    member.owner = job.eid
                    member.since = now
                    member.uses += 1
                    self.cursor = (i+1) % len(self.members)
                    callback(now, job)
                    return
            raise RuntimeError("No free DBPool member")
        super().seize(t, ent, reserve)

    def release(self, t, sim, ent):
        member = next((m for m in self.members if m.owner == ent.eid), None)
        if member is None:
            raise RuntimeError("Entity does not own a DBPool member")
        member.busy_sec += t-member.since
        member.owner = None
        super().release(t, sim)

    def summary(self, end_t):
        stats = super().summary(end_t)
        rows = [dict(name=m.name, capacity=1, uses=m.uses, busy_end=int(m.owner is not None),
                     busy_sec=round(m.busy_sec + (end_t-m.since if m.owner is not None else 0),6))
                for m in self.members]
        assert sum(m.uses for m in self.members) == self.uses
        assert sum(r["busy_end"] for r in rows) == self.busy_count
        assert abs(sum(r["busy_sec"] for r in rows)-self.busy_area.area)<0.0001
        return {**stats,"set":{"name":"DBPool","selection":"Cyclical","members":rows}}


def crud_choice(u):
    return "insert" if u < .50 else "update" if u < .85 else "delete"


@dataclass
class SimConfig:
    duration_sec: float = 10800.0
    seed: int = 42
    # Интенсивности поступления (средний интервал EXPO, сек)
    t_user: float = 8.0
    t_admin: float = 32.0
    t_sync: float = 20.0
    # Вместимости ресурсов
    cap_mobile: int = 15
    cap_auth: int = 2
    cap_search: int = 2      # Фактор X1
    cap_cache: int = 4
    cap_db: int = 2          # Фактор X2
    cap_media: int = 4
    cap_sync: int = 4
    # Параметры обработки и вероятностей
    t_search: float = 11.5   # Фактор X3 (среднее TRIA поиска FTS, сек)
    t_crud_mean: float = 16.0
    t_sync_mean: float = 11.5
    p_cache_hit: float = 0.35
    p_denied: float = 0.05
    p_err: float = 0.035


class VWArenaSimulator:
    def __init__(self, cfg: SimConfig) -> None:
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)
        self.crud_rng = random.Random(cfg.seed+100000)
        self.operations = dict(insert=0, update=0, delete=0)
        self.now = 0.0
        self.seq = 0
        self.eid_seq = 0
        self.ev_queue: List[Tuple[float, int, Callable[[], None]]] = []

        # Очереди (модуль Queue)
        self.queues: Dict[str, SimQueue] = {
            "MobileUI.Queue": SimQueue("MobileUI.Queue", "FIFO"),
            "Auth.Queue": SimQueue("Auth.Queue", "FIFO"),
            "Search.Queue": SimQueue("Search.Queue", "LOWEST_PRIORITY"),
            "Cache.Queue": SimQueue("Cache.Queue", "FIFO"),
            "DB.Queue": SimQueue("DB.Queue", "LOWEST_PRIORITY"),
            "Media.Queue": SimQueue("Media.Queue", "FIFO"),
            "Sync.Queue": SimQueue("Sync.Queue", "FIFO"),
            "AuditBatch.Queue": SimQueue("AuditBatch.Queue", "FIFO"),
        }

        # Ресурсы (модуль Resource + Schedule)
        self.resources: Dict[str, SimResource] = {
            "MobileUI": SimResource("MobileUI", cfg.cap_mobile, 30.0, 10.0, 0.20, self.queues["MobileUI.Queue"], "Fixed Capacity"),
            "AuthService": SimResource("AuthService", cfg.cap_auth, 45.0, 15.0, 0.30, self.queues["Auth.Queue"], "Fixed Capacity"),
            "SearchEngine": ScheduledResource(CapacitySchedule("SearchCapacity",cfg.duration_sec,cfg.cap_search),self.queues["Search.Queue"]),
            "CacheManager": SimResource("CacheManager", cfg.cap_cache, 25.0, 8.0, 0.10, self.queues["Cache.Queue"], "Fixed Capacity"),
            "DBServer": ResourceSet(cfg.cap_db,self.queues["DB.Queue"]),
            "MediaRenderer": SimResource("MediaRenderer", cfg.cap_media, 40.0, 12.0, 0.25, self.queues["Media.Queue"], "Fixed Capacity"),
            "SyncWorker": SimResource("SyncWorker", cfg.cap_sync, 35.0, 10.0, 0.20, self.queues["Sync.Queue"], "Fixed Capacity"),
        }



        # Переменные (модуль Variable)
        self.variables: Dict[str, float] = {
            "vTotalQueries": 0,
            "vCacheHits": 0,
            "vAuthDenied": 0,
            "vSyncErrors": 0,
            "vMediaRendered": 0,
            "vAuditBatches": 0,
            "vTotalCost": 0.0,
        }

        # Статистика по сущностям и процессам
        self.created_counts: Dict[str, int] = {k: 0 for k in ENTITY_SPECS}
        self.disposed_counts: Dict[str, int] = {k: 0 for k in ENTITY_SPECS}
        self.dispose_reasons: Dict[str, int] = {
            "success_view": 0,
            "success_crud": 0,
            "success_sync": 0,
            "auth_denied": 0,
            "sync_db_error": 0,
            "audit_batch": 0,
        }
        self.active_entities: Dict[int, Entity] = {}
        self.wip_by_type: Dict[str, TimePersistent] = {k: TimePersistent(0.0) for k in ENTITY_SPECS}
        self.wip_total = TimePersistent(0.0)

        self.cycle_tally: Dict[str, Tally] = {k: Tally() for k in ENTITY_SPECS}
        self.wait_tally: Dict[str, Tally] = {k: Tally() for k in ENTITY_SPECS}
        self.va_cost_tally: Dict[str, Tally] = {k: Tally() for k in ENTITY_SPECS}
        self.nva_cost_tally: Dict[str, Tally] = {k: Tally() for k in ENTITY_SPECS}
        self.wait_cost_tally: Dict[str, Tally] = {k: Tally() for k in ENTITY_SPECS}
        self.total_cost_tally: Dict[str, Tally] = {k: Tally() for k in ENTITY_SPECS}

        self.process_tallies: Dict[str, Tally] = {}
        self.audit_buffer: List[Entity] = []
        self.timeseries: List[Dict[str, float]] = []

    # --- Генераторы распределений (согласованные с Arena) ---
    def expo(self, mean: float) -> float:
        return self.rng.expovariate(1.0 / max(1e-6, mean))

    def norm(self, mean: float, std: float) -> float:
        return max(0.05, self.rng.gauss(mean, std))

    def tria(self, low: float, mode: float, high: float) -> float:
        return self.rng.triangular(low, high, mode)

    def unif(self, low: float, high: float) -> float:
        return self.rng.uniform(low, high)

    def schedule(self, dt: float, fn: Callable[[], None]) -> None:
        t = self.now + max(0.0, dt)
        if t <= self.cfg.duration_sec:
            self.seq += 1
            heapq.heappush(self.ev_queue, (t, self.seq, fn))

    def record_proc(self, name: str, dt: float) -> None:
        if name not in self.process_tallies:
            self.process_tallies[name] = Tally()
        self.process_tallies[name].record(dt)

    def add_cost(self, ent: Entity, dt: float, res_name: Optional[str], va: bool) -> None:
        holding = ENTITY_SPECS[ent.etype]["holding_cost_hr"] * (dt / 3600.0)
        res_cost = 0.0
        if res_name is not None:
            res_cost = self.resources[res_name].busy_hr * (dt / 3600.0) + self.resources[res_name].per_use
        if va:
            ent.va_time += dt
            ent.va_cost += holding + res_cost
        else:
            ent.nva_time += dt
            ent.nva_cost += holding + res_cost

    # --- Создание и уничтожение сущностей ---
    def spawn(self, etype: str, is_audit: bool = False) -> Entity:
        self.eid_seq += 1
        spec = ENTITY_SPECS[etype]
        ent = Entity(
            eid=self.eid_seq,
            etype=etype,
            created_at=self.now,
            priority=self.tria(1.0, 2.0, 5.0),
            payload_kb=self.norm(180.0, 45.0),
            session_ttl=self.expo(600.0),
            req_class=self.unif(0.0, 1.0),
            picture=spec["picture"],
            va_cost=spec["init_va"],
            nva_cost=spec["init_nva"],
            is_audit_copy=is_audit,
        )
        self.created_counts[etype] += 1
        self.active_entities[ent.eid] = ent
        cnt_type = sum(1 for e in self.active_entities.values() if e.etype == etype)
        self.wip_by_type[etype].update(self.now, cnt_type)
        self.wip_total.update(self.now, len(self.active_entities))
        return ent

    def dispose(self, ent: Entity, reason: str) -> None:
        if ent.eid not in self.active_entities:
            return
        del self.active_entities[ent.eid]
        self.disposed_counts[ent.etype] += 1
        self.dispose_reasons[reason] = self.dispose_reasons.get(reason, 0) + 1
        cnt_type = sum(1 for e in self.active_entities.values() if e.etype == ent.etype)
        self.wip_by_type[ent.etype].update(self.now, cnt_type)
        self.wip_total.update(self.now, len(self.active_entities))

        if ent.etype in ("UserQuery", "AdminCRUD"):
            ui = self.resources["MobileUI"]
            ent.va_cost += ui.per_use + ui.busy_hr * (self.now-ent.ui_start)/3600
        cycle = max(0.0, self.now - ent.created_at)
        tot_cost = ent.va_cost + ent.nva_cost + ent.wait_cost
        self.cycle_tally[ent.etype].record(cycle)
        self.wait_tally[ent.etype].record(ent.wait_time)
        self.va_cost_tally[ent.etype].record(ent.va_cost)
        self.nva_cost_tally[ent.etype].record(ent.nva_cost)
        self.wait_cost_tally[ent.etype].record(ent.wait_cost)
        self.total_cost_tally[ent.etype].record(tot_cost)
        self.variables["vTotalCost"] += tot_cost

    # --- Область 1: Create + Assign ---
    def schedule_arrivals(self) -> None:
        def next_user() -> None:
            ent = self.spawn("UserQuery")
            self.variables["vTotalQueries"] += 1
            self.enter_area2_ui(ent)
            self.schedule(self.expo(self.cfg.t_user), next_user)

        def next_admin() -> None:
            ent = self.spawn("AdminCRUD")
            self.variables["vTotalQueries"] += 1
            self.enter_area2_ui(ent)
            self.schedule(self.expo(self.cfg.t_admin), next_admin)

        def next_sync() -> None:
            ent = self.spawn("SyncPacket")
            self.variables["vTotalQueries"] += 1
            self.enter_area2_auth_or_sync(ent)
            self.schedule(self.expo(self.cfg.t_sync), next_sync)

        self.schedule(self.expo(self.cfg.t_user), next_user)
        self.schedule(self.expo(self.cfg.t_admin), next_admin)
        self.schedule(self.expo(self.cfg.t_sync), next_sync)

        # Семплирование временных рядов каждые 600 с (10 мин)
        def sample_ts() -> None:
            self.timeseries.append({
                "t_min": round(self.now / 60.0, 1),
                "t_hr": round(self.now / 3600.0, 3),
                "errors_cum": self.variables["vAuthDenied"] + self.variables["vSyncErrors"],
                "auth_denied": self.variables["vAuthDenied"],
                "sync_errors": self.variables["vSyncErrors"],
                "search_q": len(self.queues["Search.Queue"].items),
                "db_q": len(self.queues["DB.Queue"].items),
                "wip": len(self.active_entities),
            })
            self.schedule(600.0, sample_ts)

        self.schedule(600.0, sample_ts)

    # --- Область 2: MobileUI (Seize Delay) -> AuthService (Seize Delay Release) -> Decide 1, Decide 2 ---
    def enter_area2_ui(self, ent: Entity) -> None:
        t0 = self.now
        def after_seize_ui(t: float, e: Entity) -> None:
            e.mobile_seized = True
            e.ui_start = t
            dt = self.tria(0.4, 0.8, 1.5)
            self.add_cost(e, dt, None, va=True)
            def done_ui() -> None:
                self.record_proc("Считывание команды Android UI", self.now - t0)
                self.enter_area2_auth_or_sync(e)
            self.schedule(dt, done_ui)
        self.resources["MobileUI"].seize(self.now, ent, after_seize_ui)

    def enter_area2_auth_or_sync(self, ent: Entity) -> None:
        t0 = self.now
        def after_seize_auth(t: float, e: Entity) -> None:
            dt = self.norm(2.0, 0.45)
            self.add_cost(e, dt, "AuthService", va=True)
            def done_auth() -> None:
                self.resources["AuthService"].release(self.now, self)
                self.record_proc("Проверка JWT и прав RBAC", self.now - t0)
                # Decide 1 (2-way by Condition): отказ RBAC для AdminCRUD
                if e.etype == "AdminCRUD" and e.req_class < self.cfg.p_denied:
                    self.variables["vAuthDenied"] += 1
                    dt_notify = self.tria(0.3, 0.5, 0.9)
                    self.add_cost(e, dt_notify, None, va=False)
                    def finish_denied() -> None:
                        if e.mobile_seized:
                            self.resources["MobileUI"].release(self.now, self)
                            e.mobile_seized = False
                        self.dispose(e, "auth_denied")
                    self.schedule(dt_notify, finish_denied)
                    return

                # Decide 2 (N-way by Condition) по EntityType
                if e.etype == "UserQuery":
                    self.enter_area3_search_cache(e)
                elif e.etype == "AdminCRUD":
                    self.enter_area4_crud(e)
                else:
                    self.enter_area4_sync(e)
            self.schedule(dt, done_auth)
        self.resources["AuthService"].seize(self.now, ent, after_seize_auth)

    # --- Область 3: Поиск, кэширование RAM/Disk, Separate -> Batch аудита ---
    def enter_area3_search_cache(self, ent: Entity) -> None:
        # Decide 3 (2-way by Chance): cache hit vs miss
        if self.rng.random() < self.cfg.p_cache_hit:
            self.variables["vCacheHits"] += 1
            t0 = self.now
            def after_seize_cache(t: float, e: Entity) -> None:
                dt = self.tria(0.3, 0.6, 1.1)
                self.add_cost(e, dt, "CacheManager", va=True)
                def done_cache() -> None:
                    self.resources["CacheManager"].release(self.now, self)
                    self.record_proc("Чтение из кэша RAM/Disk", self.now - t0)
                    self.separate_audit_and_render(e)
                self.schedule(dt, done_cache)
            self.resources["CacheManager"].seize(self.now, ent, after_seize_cache)
        else:
            t0 = self.now
            def after_seize_search(t: float, e: Entity) -> None:
                m = self.cfg.t_search
                dt = self.tria(0.6 * m, m, 1.4 * m)
                self.add_cost(e, dt, "SearchEngine", va=True)
                def done_search() -> None:
                    self.resources["SearchEngine"].release(self.now, self)
                    self.record_proc("Полнотекстовый поиск FTS", self.now - t0)
                    # Обновление кэша
                    t1 = self.now
                    def after_seize_upd(t_u: float, e_u: Entity) -> None:
                        dt_u = self.expo(0.9)
                        self.add_cost(e_u, dt_u, "CacheManager", va=False)
                        def done_upd() -> None:
                            self.resources["CacheManager"].release(self.now, self)
                            self.record_proc("Обновление кэша RAM/Disk", self.now - t1)
                            self.separate_audit_and_render(e_u)
                        self.schedule(dt_u, done_upd)
                    self.resources["CacheManager"].seize(self.now, e, after_seize_upd)
                self.schedule(dt, done_search)
            self.resources["SearchEngine"].seize(self.now, ent, after_seize_search)

    def separate_audit_and_render(self, ent: Entity) -> None:
        # Separate: создаем копию AuditLog -> Batch по 10 событий -> Dispose
        audit_ent = self.spawn("AuditLog", is_audit=True)
        self.audit_buffer.append(audit_ent)
        self.queues["AuditBatch.Queue"].length_stat.update(self.now, len(self.audit_buffer))
        if len(self.audit_buffer) >= 10:
            self.variables["vAuditBatches"] += 1
            for ae in self.audit_buffer:
                ae.wait_time = self.now - ae.created_at
                ae.wait_cost = ae.wait_time * ENTITY_SPECS["AuditLog"]["holding_cost_hr"]/3600
                self.queues["AuditBatch.Queue"].wait_tally.record(ae.wait_time)
                self.dispose(ae, "audit_batch")
            self.audit_buffer.clear()
            self.queues["AuditBatch.Queue"].length_stat.update(self.now, 0)

        # Оригинал идет в Область 5 (Рендеринг карточки и WebP-галереи)
        self.enter_area5_render(ent, "success_view")

    # --- Область 4: Администрирование CRUD и фоновая синхронизация ---
    def enter_area4_crud(self, ent: Entity) -> None:
        t0 = self.now
        u = self.crud_rng.random()
        self.operations[crud_choice(u)] += 1
        def after_seize_db(t: float, e: Entity) -> None:
            dt = self.norm(self.cfg.t_crud_mean, 2.8)
            self.add_cost(e, dt, "DBServer", va=True)
            def done_db() -> None:
                self.resources["DBServer"].release(self.now, self, e)
                self.record_proc("Валидация и ACID-транзакция CRUD", self.now - t0)
                # Decide 4 (2-way by Chance): конфликт после выбора операции
                if self.rng.random() < self.cfg.p_err:
                    self.variables["vSyncErrors"] += 1
                    dt_rb = self.tria(0.5, 1.0, 2.0)
                    self.add_cost(e, dt_rb, None, va=False)
                    def done_rb() -> None:
                        if e.mobile_seized:
                            self.resources["MobileUI"].release(self.now, self)
                            e.mobile_seized = False
                        self.dispose(e, "sync_db_error")
                    self.schedule(dt_rb, done_rb)
                else:
                    self.enter_area5_render(e, "success_crud")
            self.schedule(dt, done_db)
        self.resources["DBServer"].seize(self.now, ent, after_seize_db)

    def enter_area4_sync(self, ent: Entity) -> None:
        t0 = self.now
        def after_seize_worker(t: float, e: Entity) -> None:
            def after_seize_db(t2: float, e2: Entity) -> None:
                m = self.cfg.t_sync_mean
                dt = self.tria(0.6 * m, m, 1.5 * m)
                self.add_cost(e2, dt, "DBServer", va=True)
                worker = self.resources["SyncWorker"]
                e2.nva_cost += worker.per_use + worker.busy_hr * (t2-t+dt)/3600
                def done_sync() -> None:
                    self.resources["DBServer"].release(self.now, self, e2)
                    self.resources["SyncWorker"].release(self.now, self)
                    self.record_proc("Фоновая синхронизация WorkManager", self.now - t0)
                    if self.rng.random() < self.cfg.p_err:
                        self.variables["vSyncErrors"] += 1
                        self.dispose(e2, "sync_db_error")
                    else:
                        self.dispose(e2, "success_sync")
                self.schedule(dt, done_sync)
            self.resources["DBServer"].seize(self.now, e, after_seize_db)
        self.resources["SyncWorker"].seize(self.now, ent, after_seize_worker)

    # --- Область 5: Декодирование WebP, рендеринг и освобождение MobileUI ---
    def enter_area5_render(self, ent: Entity, reason: str) -> None:
        t0 = self.now
        def after_seize_media(t: float, e: Entity) -> None:
            dt = self.tria(1.5, 2.8, 4.5)
            self.add_cost(e, dt, "MediaRenderer", va=True)
            def done_media() -> None:
                self.resources["MediaRenderer"].release(self.now, self)
                self.record_proc("Декодирование WebP и рендеринг UI", self.now - t0)
                self.variables["vMediaRendered"] += 1
                if e.mobile_seized:
                    self.resources["MobileUI"].release(self.now, self)
                    e.mobile_seized = False
                self.dispose(e, reason)
            self.schedule(dt, done_media)
        self.resources["MediaRenderer"].seize(self.now, ent, after_seize_media)

    # --- Запуск симуляции ---
    def run(self) -> Dict[str, Any]:
        self.schedule_arrivals()
        while self.ev_queue:
            t, _, fn = heapq.heappop(self.ev_queue)
            if t > self.cfg.duration_sec:
                break
            self.now = t
            fn()

        end_t = self.cfg.duration_sec
        entities_out: Dict[str, Any] = {}
        for et in ENTITY_SPECS:
            wip_stat = self.wip_by_type[et].finalize(end_t)
            entities_out[et] = {
                "name_ru": ENTITY_SPECS[et]["name_ru"],
                "in": self.created_counts[et],
                "out": self.disposed_counts[et],
                "wip_end": int(wip_stat["end"]),
                "wip": wip_stat,
                "cycle_time": self.cycle_tally[et].summary(),
                "wait_time": self.wait_tally[et].summary(),
                "va_cost": self.va_cost_tally[et].summary(),
                "nva_cost": self.nva_cost_tally[et].summary(),
                "wait_cost": self.wait_cost_tally[et].summary(),
                "total_cost": self.total_cost_tally[et].summary(),
            }

        queues_out: Dict[str, Any] = {}
        for qn, q in self.queues.items():
            queues_out[qn] = {
                "rule": q.rule,
                "length": q.length_stat.finalize(end_t),
                "wait_time_sec": q.wait_tally.summary(),
            }

        resources_out: Dict[str, Any] = {}
        for rn, r in self.resources.items():
            resources_out[rn] = r.summary(end_t)

        processes_out: Dict[str, Any] = {pn: pt.summary() for pn, pt in self.process_tallies.items()}

        total_wip_stat = self.wip_total.finalize(end_t)
        # Исключаем AuditLog из пользовательского WIP (ожидающие пакеты аудита буферизуются отдельно)
        wip_requests_end = sum(
            1 for e in self.active_entities.values() if e.etype != "AuditLog"
        )

        return {
            "config": {**vars(self.cfg),
                "duration_sec": self.cfg.duration_sec,
                "t_user": self.cfg.t_user,
                "t_admin": self.cfg.t_admin,
                "t_sync": self.cfg.t_sync,
                "cap_search": self.cfg.cap_search,
                "cap_db": self.cfg.cap_db,
                "t_search": self.cfg.t_search,
                "p_cache_hit": self.cfg.p_cache_hit,
                "p_denied": self.cfg.p_denied,
                "p_err": self.cfg.p_err,
            },
            "summary": {
                "crud_operations": self.operations,
                "total_in_requests": self.created_counts["UserQuery"] + self.created_counts["AdminCRUD"] + self.created_counts["SyncPacket"],
                "total_out_requests": self.disposed_counts["UserQuery"] + self.disposed_counts["AdminCRUD"] + self.disposed_counts["SyncPacket"],
                "wip_requests_end": wip_requests_end,
                "wip_total_stat": total_wip_stat,
                "total_errors": int(self.variables["vAuthDenied"] + self.variables["vSyncErrors"]),
                "auth_denied": int(self.variables["vAuthDenied"]),
                "sync_errors": int(self.variables["vSyncErrors"]),
                "cache_hits": int(self.variables["vCacheHits"]),
                "media_rendered": int(self.variables["vMediaRendered"]),
                "audit_batches": int(self.variables["vAuditBatches"]),
                "total_entity_cost": round(self.variables["vTotalCost"], 2),
                "dispose_reasons": self.dispose_reasons,
            },
            "entities": entities_out,
            "queues": queues_out,
            "resources": resources_out,
            "processes": processes_out,
            "timeseries": self.timeseries,
        }


def run_replications(cfg: SimConfig, n_rep: int = 5) -> Dict[str, Any]:
    """Запуск n_rep репликаций для устойчивой оценки (как в Arena Replications)."""
    reps = []
    for i in range(n_rep):
        c = SimConfig(**{**cfg.__dict__, "seed": cfg.seed + i * 17})
        reps.append(VWArenaSimulator(c).run())

    avg_wip = sum(r["summary"]["wip_requests_end"] for r in reps) / n_rep
    avg_q_search = sum(r["queues"]["Search.Queue"]["length"]["avg"] for r in reps) / n_rep
    avg_q_db = sum(r["queues"]["DB.Queue"]["length"]["avg"] for r in reps) / n_rep
    avg_util_search = sum(r["resources"]["SearchEngine"]["utilization_pct"] for r in reps) / n_rep
    avg_util_db = sum(r["resources"]["DBServer"]["utilization_pct"] for r in reps) / n_rep
    avg_ct_user = sum(r["entities"]["UserQuery"]["cycle_time"]["avg"] for r in reps) / n_rep
    avg_cost = sum(r["summary"]["total_entity_cost"] for r in reps) / n_rep

    return {
        "n_rep": n_rep,
        "rep0": reps[0],
        "avg_wip_end": round(avg_wip, 2),
        "avg_q_search": round(avg_q_search, 3),
        "avg_q_db": round(avg_q_db, 3),
        "avg_util_search_pct": round(avg_util_search, 2),
        "avg_util_db_pct": round(avg_util_db, 2),
        "avg_cycle_user_sec": round(avg_ct_user, 2),
        "avg_total_cost": round(avg_cost, 2),
    }



def self_test():
    """Deterministic boundary and routing checks without writing any files."""
    from types import SimpleNamespace
    def job(i, priority=1):
        return SimpleNamespace(eid=i,priority=priority,etype="UserQuery", wait_cost=0., wait_time=0.)
    assert [crud_choice(x) for x in (0,.499,.50,.849,.85,.999)] == ["insert","insert","update","update","delete","delete"]
    for cap in (1,2,3):
        search=ScheduledResource(CapacitySchedule("SearchCapacity",10,cap),SimQueue("Search.Queue"))
        arrived=[]
        for i in range(3):
            search.seize(0,job(i),lambda t,e: arrived.append(e.eid))
        assert len(arrived)==cap and len(search.queue.items)==3-cap
        assert search.plan.at(10)==cap
    pool=ResourceSet(2,SimQueue("DB.Queue","LOWEST_PRIORITY"))
    order=[]
    def log(t,e):
        order.append((e.eid,next(m.name for m in pool.members if m.owner==e.eid)))
    for i in (1,2):
        pool.seize(i,job(i),log)
        pool.release(i+.5,None,job(i))
    pool.seize(3,job(3),log)
    pool.seize(4,job(4),log)
    pool.seize(5,job(5,4),log)
    pool.seize(6,job(6,1),log)
    pool.release(7,None,job(3))
    pool.release(8,None,job(4))
    assert order==[(1,"DB1"),(2,"DB2"),(3,"DB1"),(4,"DB2"),(6,"DB1"),(5,"DB2")]
    assert pool.queue.wait_tally.count==6 and pool.queue.wait_tally.total==4
    pool.summary(9)
    for p in (0.,1.):
        result=VWArenaSimulator(SimConfig(duration_sec=1800,seed=101,p_denied=p,p_err=p,p_cache_hit=p)).run()
        a=result["summary"]
        assert all(result["entities"][k]["in"]>0 for k in ("UserQuery","AdminCRUD","SyncPacket"))
        assert (a["auth_denied"]>0)==bool(p) and (a["cache_hits"]>0)==bool(p)
        assert (a["sync_errors"]>0)==bool(p)
        assert (sum(a["crud_operations"].values())>0)==(p==0.)
        assert a["total_in_requests"]==a["total_out_requests"]+a["wip_requests_end"]


def main() -> None:
    self_test()
    # 1. ЛР5: Базовый калиброванный прогон (3 часа = 10800 с)
    lr5_cfg = SimConfig(
        duration_sec=10800.0,
        seed=101,
        t_user=8.0,
        t_admin=32.0,
        t_sync=20.0,
        cap_search=2,
        cap_db=2,
        t_search=11.5,
        t_crud_mean=16.0,
        t_sync_mean=11.5,
        p_cache_hit=0.35,
        p_denied=0.05,
        p_err=0.035,
    )
    lr5_res = VWArenaSimulator(lr5_cfg).run()

    # 2. ЛР6: Верификация (уровень 2) и Валидация (уровень 3), 3 часа = 10800 с
    # Эталон Уровня 2 (входы-выходы учебного сценария на 3 часа)
    lr6_target_io = {
        "duration_hr": 3.0,
        "in_user": 1350,
        "in_admin": 340,
        "in_sync": 540,
        "out_success_min": 2100,
        "total_errors": 48,
        "avg_cycle_user_sec": 14.0,
    }
    # Прогон 6.1: некорректная модель (заниженный поток UserQuery + завышенный процент сбоев/отказов)
    lr6_verif_before_cfg = SimConfig(
        duration_sec=10800.0,
        seed=202,
        t_user=12.5,
        t_admin=32.0,
        t_sync=20.0,
        cap_search=2,
        cap_db=2,
        t_search=11.5,
        t_crud_mean=16.0,
        t_sync_mean=11.5,
        p_cache_hit=0.35,
        p_denied=0.14,
        p_err=0.13,
    )
    lr6_verif_before = VWArenaSimulator(lr6_verif_before_cfg).run()

    # Прогон 6.2: верифицированная модель (исправлены t_user=8.0, p_denied=0.05, p_err=0.035)
    lr6_verif_after = lr5_res

    # Эталон Уровня 3 (подпроцессы, очереди и ресурсы за 3 часа)
    lr6_target_sub = {
        "duration_hr": 3.0,
        "util_search_pct": 48.0,
        "util_db_pct": 58.0,
        "wait_search_max_sec": 5.0,
        "wait_db_max_sec": 8.0,
        "wip_end_max": 8,
    }
    # Прогон 6.3: невалидная по внутренним ресурсам (1 SearchEngine, 1 DBServer, медленный FTS 14 с)
    lr6_valid_before_cfg = SimConfig(
        duration_sec=10800.0,
        seed=303,
        t_user=8.0,
        t_admin=32.0,
        t_sync=20.0,
        cap_search=1,
        cap_db=1,
        t_search=14.0,
        t_crud_mean=16.0,
        t_sync_mean=11.5,
        p_cache_hit=0.35,
        p_denied=0.05,
        p_err=0.035,
    )
    lr6_valid_before = VWArenaSimulator(lr6_valid_before_cfg).run()
    # Прогон 6.4: валидная модель (2 SearchEngine, 2 DBServer, FTS 11.5 с)
    lr6_valid_after = lr6_verif_after

    # 3. ЛР7: Полный факторный план 2^3 (пиковая часовая нагрузка, 3600 с, 12 репликаций на точку)
    # Факторы:
    # X1: cap_search in [1, 3]
    # X2: cap_db in [1, 3]
    # X3: t_search in [4.0, 12.0] сек
    # Порядок точек как в методичке Табл. 1 (стр. 20)
    plan_coded = [
        (-1, -1, +1),
        (+1, -1, -1),
        (-1, +1, -1),
        (+1, +1, +1),
        (-1, -1, -1),
        (+1, -1, +1),
        (-1, +1, +1),
        (+1, +1, -1),
    ]
    x1_min, x1_max = 1, 3
    x2_min, x2_max = 1, 3
    x3_min, x3_max = 4.0, 12.0

    experiments = []
    for idx, (c1, c2, c3) in enumerate(plan_coded, start=1):
        X1 = x1_min if c1 == -1 else x1_max
        X2 = x2_min if c2 == -1 else x2_max
        X3 = x3_min if c3 == -1 else x3_max
        exp_cfg = SimConfig(
            duration_sec=3600.0,
            seed=500 + idx * 10,
            t_user=5.0,       # Пиковая нагрузка (~720 запросов/час)
            t_admin=22.0,     # ~163 CRUD/час
            t_sync=14.0,      # ~257 пакетов синхронизации/час
            cap_mobile=20,
            cap_auth=3,
            cap_cache=5,
            cap_media=6,
            cap_sync=5,
            cap_search=X1,
            cap_db=X2,
            t_search=X3,
            t_crud_mean=16.0,
            t_sync_mean=12.0,
            p_cache_hit=0.30,
            p_denied=0.05,
            p_err=0.035,
        )
        rep_res = run_replications(exp_cfg, n_rep=12)
        Y_val = round(rep_res["avg_wip_end"], 2)
        experiments.append({
            "run": idx,
            "x1": c1, "x2": c2, "x3": c3,
            "X1": X1, "X2": X2, "X3": X3,
            "Y": Y_val,
            "avg_q_search": rep_res["avg_q_search"],
            "avg_q_db": rep_res["avg_q_db"],
            "avg_util_search_pct": rep_res["avg_util_search_pct"],
            "avg_util_db_pct": rep_res["avg_util_db_pct"],
            "avg_cycle_user_sec": rep_res["avg_cycle_user_sec"],
            "avg_total_cost": rep_res["avg_total_cost"],
        })

    # МНК в кодированных координатах (главные эффекты + парные взаимодействия):
    # Y = b0 + b1*x1 + b2*x2 + b3*x3 + b12*x1*x2 + b13*x1*x3 + b23*x2*x3
    N = len(experiments)
    b0 = sum(e["Y"] for e in experiments) / N
    b1 = sum(e["x1"] * e["Y"] for e in experiments) / N
    b2 = sum(e["x2"] * e["Y"] for e in experiments) / N
    b3 = sum(e["x3"] * e["Y"] for e in experiments) / N
    b12 = sum(e["x1"] * e["x2"] * e["Y"] for e in experiments) / N
    b13 = sum(e["x1"] * e["x3"] * e["Y"] for e in experiments) / N
    b23 = sum(e["x2"] * e["x3"] * e["Y"] for e in experiments) / N

    def y_pred_coded(x1: float, x2: float, x3: float) -> float:
        return b0 + b1 * x1 + b2 * x2 + b3 * x3 + b12 * x1 * x2 + b13 * x1 * x3 + b23 * x2 * x3

    sse = 0.0
    sst = 0.0
    for e in experiments:
        yh = y_pred_coded(e["x1"], e["x2"], e["x3"])
        e["Y_hat"] = round(yh, 4)
        e["abs_err"] = round(abs(e["Y"] - yh), 4)
        sse += (e["Y"] - yh) ** 2
        sst += (e["Y"] - b0) ** 2
    r2 = 1.0 - sse / sst if sst > 0 else 1.0

    # Перевод в натуральные координаты X1 = x1 + 2 => x1 = X1 - 2; X2 = x2 + 2 => x2 = X2 - 2; X3 = 4*x3 + 8 => x3 = (X3 - 8)/4
    c12 = b12
    c13 = b13 / 4.0
    c23 = b23 / 4.0
    c1 = b1 - 2.0 * b12 - 2.0 * b13
    c2 = b2 - 2.0 * b12 - 2.0 * b23
    c3 = (b3 - 2.0 * b13 - 2.0 * b23) / 4.0
    c0 = b0 - 2.0 * b1 - 2.0 * b2 - 2.0 * b3 + 4.0 * b12 + 4.0 * b13 + 4.0 * b23

    # Поиск экстремумов на всех 8 вершинах и сетке
    best_min = min(experiments, key=lambda e: e["Y_hat"])
    best_max = max(experiments, key=lambda e: e["Y_hat"])

    # Контрольное сравнение исходной конфигурации в час пик (2, 2, 11.5) и оптимальной (X1*, X2*, X3*) за 3 часа
    base_peak_cfg = SimConfig(
        duration_sec=10800.0, seed=777,
        t_user=5.0, t_admin=22.0, t_sync=14.0,
        cap_mobile=20, cap_auth=3, cap_cache=5, cap_media=6, cap_sync=5,
        cap_search=2, cap_db=2, t_search=11.5,
        t_crud_mean=16.0, t_sync_mean=12.0,
        p_cache_hit=0.30, p_denied=0.05, p_err=0.035,
    )
    opt_peak_cfg = SimConfig(
        duration_sec=10800.0, seed=777,
        t_user=5.0, t_admin=22.0, t_sync=14.0,
        cap_mobile=20, cap_auth=3, cap_cache=5, cap_media=6, cap_sync=5,
        cap_search=best_min["X1"], cap_db=best_min["X2"], t_search=best_min["X3"],
        t_crud_mean=16.0, t_sync_mean=12.0,
        p_cache_hit=0.30, p_denied=0.05, p_err=0.035,
    )
    lr7_before_opt = VWArenaSimulator(base_peak_cfg).run()
    lr7_after_opt = VWArenaSimulator(opt_peak_cfg).run()

    paired = []
    for cap in (1,3):
        cfg = SimConfig(**{**vars(opt_peak_cfg), "duration_sec":3600, "cap_search":cap, "seed":2000})
        stats = run_replications(cfg,12)
        paired.append({"cap_search":cap, **{k:v for k,v in stats.items() if k!="rep0"}})
    results = {
        "lr5_base": lr5_res,
        "lr6": {
            "target_io": lr6_target_io,
            "verif_before": lr6_verif_before,
            "verif_after": lr6_verif_after,
            "target_sub": lr6_target_sub,
            "valid_before": lr6_valid_before,
            "valid_after": lr6_valid_after,
        },
        "lr7": {
            "factors": {
                "X1": {"name": "Количество обработчиков SearchEngine", "min": x1_min, "max": x1_max, "unit": "шт."},
                "X2": {"name": "Количество обработчиков DBServer", "min": x2_min, "max": x2_max, "unit": "шт."},
                "X3": {"name": "Среднее время FTS-поиска t_search", "min": x3_min, "max": x3_max, "unit": "с"},
            },
            "experiments": experiments,
            "paired": paired,
            "regression_coded": {
                "b0": round(b0, 4),
                "b1": round(b1, 4),
                "b2": round(b2, 4),
                "b3": round(b3, 4),
                "b12": round(b12, 4),
                "b13": round(b13, 4),
                "b23": round(b23, 4),
                "sse": round(sse, 4),
                "sst": round(sst, 4),
                "r2": round(r2, 4),
            },
            "regression_natural": {
                "c0": round(c0, 4),
                "c1": round(c1, 4),
                "c2": round(c2, 4),
                "c3": round(c3, 4),
                "c12": round(c12, 4),
                "c13": round(c13, 4),
                "c23": round(c23, 4),
            },
            "extrema": {
                "min": {"X1": best_min["X1"], "X2": best_min["X2"], "X3": best_min["X3"], "Y_exp": best_min["Y"], "Y_hat": best_min["Y_hat"]},
                "max": {"X1": best_max["X1"], "X2": best_max["X2"], "X3": best_max["X3"], "Y_exp": best_max["Y"], "Y_hat": best_max["Y_hat"]},
            },
            "opt_before": lr7_before_opt,
            "opt_after": lr7_after_opt,
        },
    }

    out_path = os.path.join(os.path.dirname(__file__), "results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("Saved:", out_path)
    print("LR5 base:", lr5_res["summary"])
    print("LR6 verif before:", lr6_verif_before["summary"])
    print("LR6 valid before WIP_end:", lr6_valid_before["summary"]["wip_requests_end"],
          "Search util:", lr6_valid_before["resources"]["SearchEngine"]["utilization_pct"],
          "DB util:", lr6_valid_before["resources"]["DBServer"]["utilization_pct"])
    print("LR6 valid after WIP_end:", lr6_valid_after["summary"]["wip_requests_end"],
          "Search util:", lr6_valid_after["resources"]["SearchEngine"]["utilization_pct"],
          "DB util:", lr6_valid_after["resources"]["DBServer"]["utilization_pct"])
    print("LR7 experiments:")
    for e in experiments:
        print(f"  Run {e['run']}: ({e['X1']}, {e['X2']}, {e['X3']}) -> Y={e['Y']} (Y_hat={e['Y_hat']}), Q_s={e['avg_q_search']}, Q_db={e['avg_q_db']}")
    print("LR7 R2:", round(r2, 4), "SSE:", round(sse, 4))
    print("LR7 opt before->after WIP_end:", lr7_before_opt["summary"]["wip_requests_end"], "->", lr7_after_opt["summary"]["wip_requests_end"],
          "User CT:", lr7_before_opt["entities"]["UserQuery"]["cycle_time"]["avg"], "->", lr7_after_opt["entities"]["UserQuery"]["cycle_time"]["avg"])


if __name__ == "__main__":
    main()
