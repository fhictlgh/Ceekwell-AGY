"""Generator node producing a structured 5-row StrategyTable."""

from __future__ import annotations

import json
from typing import Any

from ceekwell.budget import DailyBudget
from ceekwell.content_loader import AppContent
from ceekwell.graph.guard import format_guard_report
from ceekwell.graph.state import TutorGraphState
from ceekwell.llm import BudgetExhaustedError, LLMCallError, LLMClient
from ceekwell.models import RouteDecision, SkillName, StrategyTable, TurnInput
from ceekwell.sanitize import clean_student_text


def build_generator_messages(
    turn_input: TurnInput,
    route: RouteDecision,
    skills_used: list[SkillName],
    content: AppContent,
    last_violations: list[str] | None = None,
) -> list[tuple[str, str]]:
    ddl = content.datasets[turn_input.dataset].ddl

    blocks: list[str] = [
        f"<dataset_schema>\n{ddl}\n</dataset_schema>",
        f"<student_question>{clean_student_text(turn_input.question)}</student_question>",
        f"<initial_sql>\n{clean_student_text(turn_input.initial_sql)}\n</initial_sql>",
    ]

    if turn_input.turn_number > 0 and turn_input.previous_sql is not None:
        blocks.append(
            f"<previous_sql>\n{clean_student_text(turn_input.previous_sql)}\n</previous_sql>"
        )

    blocks.append(
        f"<current_sql>\n{clean_student_text(turn_input.current_sql)}\n</current_sql>"
    )

    if turn_input.note.strip():
        blocks.append(f"<student_note>{clean_student_text(turn_input.note)}</student_note>")

    if turn_input.turn_number > 0 and turn_input.previous_table is not None:
        prev_json = turn_input.previous_table.model_dump_json()
        blocks.append(f"<previous_table>\n{prev_json}\n</previous_table>")

    blocks.append(f"<turn_number>{turn_input.turn_number}</turn_number>")
    blocks.append(f"<focus_history>{json.dumps(turn_input.focus_history)}</focus_history>")
    blocks.append(
        "<out_of_scope_in_student_sql>"
        f"{json.dumps(route.student_sql_out_of_scope)}"
        "</out_of_scope_in_student_sql>"
    )

    skill_blocks = []
    for skill_name in skills_used:
        spec = content.skills[skill_name]
        skill_blocks.append(f'  <skill name="{skill_name}">\n{spec.body}\n  </skill>')
    blocks.append("<skills>\n" + "\n".join(skill_blocks) + "\n</skills>")

    if last_violations:
        blocks.append(f"<guard_report>\n{format_guard_report(last_violations)}\n</guard_report>")

    return [
        ("system", content.system_prompt),
        ("human", "\n\n".join(blocks)),
    ]


def make_generate_node(
    llm_client: LLMClient,
    content: AppContent,
    budget: DailyBudget,
):
    def generate_node(state: TutorGraphState) -> dict[str, Any]:
        turn_input = state["turn_input"]
        route = state["route"]
        assert route is not None
        skills_used = state.get("skills_used", [])
        violations_history = state.get("guard_violations", [])
        last_violations = violations_history[-1] if violations_history else None
        is_retry = bool(last_violations)

        messages = build_generator_messages(
            turn_input=turn_input,
            route=route,
            skills_used=skills_used,
            content=content,
            last_violations=last_violations,
        )
        calls_before = state.get("llm_calls", 0)
        retries_before = state.get("retries", 0)

        try:
            table = llm_client.invoke_structured(
                StrategyTable,
                messages,
                budget=budget,
            )
        except BudgetExhaustedError as exc:
            return {
                "error_notice": "BUDGET_EXHAUSTED",
                "error_class": type(exc).__name__,
                "llm_calls": calls_before,
                "retries": retries_before + (1 if is_retry else 0),
            }
        except LLMCallError as exc:
            return {
                "error_notice": "LLM_ERROR",
                "error_class": type(exc).__name__,
                "llm_calls": calls_before + 1,
                "retries": retries_before + (1 if is_retry else 0),
            }

        return {
            "table": table,
            "llm_calls": calls_before + 1,
            "retries": retries_before + (1 if is_retry else 0),
        }

    return generate_node
