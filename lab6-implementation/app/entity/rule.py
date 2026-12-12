"""Правило дорожной карты — запись каталога.

Всё, чем пункты отличаются друг от друга, задано данными: условие включения,
срок (значение, единица, база), какая дата означает выполнение и тексты для
каждого статуса. Поэтому новый пункт карты, который опирается на уже
известные данные анкеты, добавляется записью каталога без изменения кода.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from app.entity.citizen import Citizen
from app.entity.enums import BaseDate, Condition, DoneFact, PointStatus, TermUnit


@dataclass(frozen=True, slots=True)
class Rule:
    """``code`` — технический ключ реализации (как id): в модели проектирования
    его нет, номер пункта дорожной карты не часть предметной области."""

    code: str
    title: str
    condition: Condition
    term_value: int
    term_unit: TermUnit
    base: BaseDate
    done_fact: DoneFact
    texts: Mapping[PointStatus, str]

    def applies(self, citizen: Citizen) -> bool:
        return citizen.matches(self.condition)

    @staticmethod
    def status(done: date | None, planned_date: date, today: date) -> PointStatus:
        if done is not None:
            return PointStatus.DONE if done <= planned_date else PointStatus.DONE_LATE
        return PointStatus.EXPIRED if today > planned_date else PointStatus.IN_PROGRESS

    def text(self, citizen: Citizen, planned_date: date, status: PointStatus) -> str:
        """Подставить в шаблон текста плановую дату, дату выполнения и договоры."""
        done = citizen.done_date(self.done_fact)
        return self.texts[status].format(
            plan=f"{planned_date:%d.%m.%Y}",
            done=f"{done:%d.%m.%Y}" if done else "",
            contracts=citizen.contracts_text(),
        )


_LETTER = "Шаблон письма: ФИО — ______, работодатель — ______, адресат — ______."


def default_rules() -> list[Rule]:
    return [
        Rule(
            code="7.1",
            title="Трудоустройство",
            condition=Condition.PATENT,
            term_value=2,
            term_unit=TermUnit.MONTHS,
            base=BaseDate.PATENT_ISSUE,
            done_fact=DoneFact.CONTRACT_DATE,
            texts={
                PointStatus.IN_PROGRESS: (
                    "Вам необходимо трудоустроиться. Срок: до {plan} "
                    "(2 месяца с даты выдачи патента)."
                ),
                PointStatus.DONE: "Трудоустройство выполнено: договор от {done}.",
                PointStatus.DONE_LATE: (
                    "Договор заключён позже срока: он должен был быть заключён "
                    "не позднее {plan}. Договор от {done}."
                ),
                PointStatus.EXPIRED: (
                    "Срок истёк: с даты выдачи патента прошло больше двух месяцев. "
                    "Проверьте, трудоустроены ли вы."
                ),
            },
        ),
        Rule(
            code="7.2",
            title="Уведомление МВД",
            condition=Condition.CONTRACT,
            term_value=2,
            term_unit=TermUnit.MONTHS,
            base=BaseDate.PATENT_ISSUE,
            # Даты отправки в анкете нет: система не может подтвердить уведомление,
            # поэтому статусов «выполнено» у этого пункта не бывает.
            done_fact=DoneFact.NONE,
            texts={
                PointStatus.IN_PROGRESS: (
                    "Направить в МВД уведомление с копией договора через Госуслуги "
                    "или по почте. Срок: до {plan}. Договоры: {contracts}. "
                    "Система не подтверждает отправку: пункт остаётся напоминанием. " + _LETTER
                ),
                PointStatus.EXPIRED: (
                    "Срок уведомления истёк: с даты выдачи патента прошло больше двух "
                    "месяцев. Проверьте, направлено ли уведомление. " + _LETTER
                ),
            },
        ),
        Rule(
            code="10.3",
            title="Регистрация по РВП",
            condition=Condition.RVP,
            term_value=7,
            term_unit=TermUnit.WORKING_DAYS,
            base=BaseDate.RVP_ISSUE,
            done_fact=DoneFact.RVP_REGISTRATION_DATE,
            texts={
                PointStatus.IN_PROGRESS: (
                    "Зарегистрироваться по месту проживания. Срок: 7 рабочих дней "
                    "с даты получения РВП, до {plan}."
                ),
                PointStatus.DONE: "Регистрация выполнена: {done}.",
                PointStatus.DONE_LATE: (
                    "Регистрация выполнена позже срока: она должна была быть "
                    "не позднее {plan}. Дата регистрации: {done}."
                ),
                PointStatus.EXPIRED: (
                    "Срок регистрации истёк: с даты получения РВП прошло больше "
                    "7 рабочих дней. Проверьте, подана ли регистрация."
                ),
            },
        ),
    ]
