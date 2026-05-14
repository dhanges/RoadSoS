import sys
import os
import json
import asyncio

from dotenv import load_dotenv
load_dotenv()

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))
from roadsos_agents.ea_agent import run as ea_run
from roadsos_agents.dispatch_agent import run as dispatch_run
from roadsos_agents.firstaid_agent import run as firstaid_run


async def run(answers: dict, bystander: dict, location: dict, report_id: str = None) -> str:
    """
    Full pipeline:
    1. EA Agent — assess, create report, return report_id
    2. Fan out Dispatch + FirstAid in parallel
    Returns report_id
    """

    print("\n[Orchestrator] Starting pipeline...")

    # 1. EA Agent — single assessment call, creates report in MongoDB
    report_id = await ea_run(answers, bystander, location, report_id=report_id)
    print(f"[Orchestrator] Report created: {report_id}")

    print("[Orchestrator] Fanning out Dispatch + FirstAid in parallel...")

    # 2. parallel fan-out
    await asyncio.gather(
        dispatch_run(report_id),
    )

    print(f"\n[Orchestrator] Pipeline complete for report: {report_id}")
    return report_id


