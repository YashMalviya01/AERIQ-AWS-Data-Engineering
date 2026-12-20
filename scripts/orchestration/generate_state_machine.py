"""Generate the AERIQ Step Functions state machine."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

OUTPUT = (
    ROOT
    / "infrastructure"
    / "orchestration"
    / "state_machine.asl.json"
)

STAGES = [
    "normalize_bronze",
    "register_bronze",
    "validate_bronze",
    "test_silver_sql",
    "silver_etl",
    "validate_silver",
    "gold_etl",
    "validate_gold",
]

states = {}

failure_handler = [
    {
        "ErrorEquals": ["States.ALL"],
        "ResultPath": "$.error",
        "Next": "RecordFailure",
    }
]

identity = {
    "execution_arn.$": "$.identity.execution_arn",
    "execution_id.$": "$.identity.execution_id",
    "run_id.$": "$.identity.run_id",
    "started_at.$": "$.identity.started_at",
}


def controller(action, payload, result_path, next_state):
    return {
        "Type": "Task",
        "Resource": "arn:aws:states:::lambda:invoke",
        "Parameters": {
            "FunctionName": "${OrchestrationFunctionArn}",
            "Payload": {
                "action": action,
                **payload,
            },
        },
        "ResultSelector": {
            "result.$": "$.Payload",
        },
        "ResultPath": result_path,
        "Next": next_state,
    }


states["Initialize"] = {
    "Type": "Task",
    "Resource": "arn:aws:states:::lambda:invoke",
    "Parameters": {
        "FunctionName": "${OrchestrationFunctionArn}",
        "Payload": {
            "action": "initialize",
            "execution_arn.$": "$$.Execution.Id",
            "execution_id.$": "$$.Execution.Name",
            "started_at.$": "$$.Execution.StartTime",
            "refresh_airports": False,
        },
    },
    "ResultSelector": {
        "execution_arn.$": "$.Payload.execution_arn",
        "execution_id.$": "$.Payload.execution_id",
        "run_id.$": "$.Payload.run_id",
        "started_at.$": "$.Payload.started_at",
        "refresh_airports.$": "$.Payload.refresh_airports",
    },
    "ResultPath": "$.identity",
    "Next": "AcquireLock",
}

states["AcquireLock"] = controller(
    "acquire_lock",
    identity,
    "$.lock",
    "CheckLock",
)

states["CheckLock"] = {
    "Type": "Choice",
    "Choices": [
        {
            "Variable": "$.lock.result.acquired",
            "BooleanEquals": True,
            "Next": "RecordStart",
        }
    ],
    "Default": "PipelineBusy",
}

states["PipelineBusy"] = {
    "Type": "Fail",
    "Error": "PipelineBusy",
    "Cause": "Another execution owns the pipeline lock.",
}

states["RecordStart"] = controller(
    "record_progress",
    {
        **identity,
        "status": "RUNNING",
        "stage": "ingestion",
    },
    "$.manifest",
    "RunIngestion",
)

states["RecordStart"]["Catch"] = failure_handler

states["RunIngestion"] = {
    "Type": "Task",
    "Resource": "arn:aws:states:::lambda:invoke",
    "Parameters": {
        "FunctionName": "${IngestionFunctionArn}",
        "Payload": {
            "run_id.$": "$.identity.run_id",
            "refresh_airports.$": "$.identity.refresh_airports",
        },
    },
    "ResultPath": None,
    "TimeoutSeconds": 660,
    "Next": "InitializeReconciliation",
    "Catch": failure_handler,
}

states["InitializeReconciliation"] = {
    "Type": "Pass",
    "Result": {
        "attempt": 0,
    },
    "ResultPath": "$.poll",
    "Next": "ReconcileIngestion",
}

states["ReconcileIngestion"] = controller(
    "reconcile_ingestion",
    {
        **identity,
        "deadline": "9999-12-31T23:59:59+00:00",
    },
    "$.reconciliation",
    "CheckReconciliation",
)

states["ReconcileIngestion"]["Catch"] = failure_handler

states["CheckReconciliation"] = {
    "Type": "Choice",
    "Choices": [
        {
            "Variable": "$.reconciliation.result.status",
            "StringEquals": "SUCCESS",
            "Next": "NormalizeBronze",
        },
        {
            "Variable": "$.reconciliation.result.status",
            "StringEquals": "FAILED",
            "Next": "ReconciliationFailed",
        },
    ],
    "Default": "CheckPollLimit",
}

states["CheckPollLimit"] = {
    "Type": "Choice",
    "Choices": [
        {
            "Variable": "$.poll.attempt",
            "NumericGreaterThanEquals": 60,
            "Next": "ReconciliationFailed",
        }
    ],
    "Default": "WaitForConsumer",
}

states["WaitForConsumer"] = {
    "Type": "Wait",
    "Seconds": 15,
    "Next": "IncrementPoll",
}

states["IncrementPoll"] = {
    "Type": "Pass",
    "Parameters": {
        "attempt.$": "States.MathAdd($.poll.attempt, 1)",
    },
    "ResultPath": "$.poll",
    "Next": "ReconcileIngestion",
}

states["ReconciliationFailed"] = {
    "Type": "Pass",
    "Parameters": {
        "Error": "IngestionReconciliationFailed",
        "Cause": "Ingestion failed or reconciliation limit reached.",
    },
    "ResultPath": "$.error",
    "Next": "RecordFailure",
}


def state_name(stage):
    return "".join(word.title() for word in stage.split("_"))


for index, stage in enumerate(STAGES):
    name = state_name(stage)

    next_state = (
        state_name(STAGES[index + 1])
        if index + 1 < len(STAGES)
        else "RecordSuccess"
    )

    states[name] = {
        "Type": "Task",
        "Resource": "arn:aws:states:::lambda:invoke",
        "Parameters": {
            "FunctionName": "${ProcessingFunctionArn}",
            "Payload": {
                "execution_id.$": "$.identity.execution_id",
                "stage": stage,
            },
        },
        "TimeoutSeconds": 960,
        "ResultPath": None,
        "Next": next_state,
        "Catch": failure_handler,
    }

states["RecordSuccess"] = controller(
    "finalize",
    {
        **identity,
        "status": "SUCCESS",
        "stage": "processing_complete",
        "details.$": "$.reconciliation.result",
    },
    "$.manifest",
    "ReleaseLock",
)

states["RecordSuccess"]["Catch"] = failure_handler

states["ReleaseLock"] = controller(
    "release_lock",
    {
        **identity,
        "safe_to_release": True,
    },
    "$.release",
    "CheckRelease",
)

states["CheckRelease"] = {
    "Type": "Choice",
    "Choices": [
        {
            "Variable": "$.release.result.released",
            "BooleanEquals": True,
            "Next": "PipelineSucceeded",
        }
    ],
    "Default": "LockReleaseFailed",
}

states["LockReleaseFailed"] = {
    "Type": "Fail",
    "Error": "LockReleaseFailed",
}

states["PipelineSucceeded"] = {
    "Type": "Succeed",
}

states["RecordFailure"] = controller(
    "finalize",
    {
        **identity,
        "status": "FAILED",
        "stage": "pipeline_failed",
        "details.$": "$.error",
    },
    "$.manifest",
    "PipelineFailed",
)

states["PipelineFailed"] = {
    "Type": "Fail",
    "Error": "PipelineFailed",
    "Cause": "Pipeline failed. Lock retained for safe recovery.",
}

definition = {
    "Comment": "AERIQ aviation data engineering pipeline",
    "StartAt": "Initialize",
    "TimeoutSeconds": 10800,
    "States": states,
}

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

OUTPUT.write_text(
    json.dumps(definition, indent=4) + "\n",
    encoding="utf-8",
)

print(f"State machine generated: {OUTPUT}")
print(f"Total states: {len(states)}")