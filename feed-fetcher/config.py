import yaml


def load_feeds(path="/app/feeds.yaml"):
    with open(path) as f:
        data = yaml.safe_load(f)
    return data.get("feeds", [])
