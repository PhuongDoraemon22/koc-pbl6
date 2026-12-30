"""Compatibility entry point for current Marketing browser QA on disposable SQL."""

from apps.backend.scripts.campaign_workflow_qa import main as campaigns
from apps.backend.scripts.koc_workspace_qa import main as kocs
from apps.backend.scripts.operations_qa import main as operations


def main():
    campaigns()
    kocs()
    operations()


if __name__ == "__main__":
    main()
