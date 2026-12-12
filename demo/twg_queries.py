from helmuth.ingest.twg import PERSISTED_QUERIES

QUERY_BUILDER = "https://teamwork-graph.atlassian.com/query-builder"


def main() -> None:
    print(f"Save these queries in the Teamwork Graph query builder ({QUERY_BUILDER}),")
    print("choosing the Helmuth app, then set the keys it returns in the backend environment.")
    for setting, (name, cypher) in PERSISTED_QUERIES.items():
        print()
        print(f"name: {name}")
        print(f"cypher: {cypher}")
        print(f"setting: {setting.upper()}=<query key>")


if __name__ == "__main__":
    main()
