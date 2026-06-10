import os
import yaml


def load_config(scoring_path="/app/scoring.yaml"):
    with open(scoring_path) as f:
        data = yaml.safe_load(f)
    s = data["scoring"]
    return {
        "thresholds": s["thresholds"],
        "dimensions": s["dimensions"],
        "anthropic_api_key": os.environ["ANTHROPIC_API_KEY"],
        "thinking_vault_path": os.environ["THINKING_VAULT_PATH"],
        "projects_path": os.environ["PROJECTS_PATH"],
    }
