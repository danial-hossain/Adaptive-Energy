# Neo4j graph load and multi-hop query

On 2026-12-12, the optional `knowledge` profile in `docker-compose.yml`
started `neo4j:5.26-community` locally. A process-only random password was
used and not written to the repository or logs. The graph was loaded from the
existing `ENTITIES` and `RELATIONS` in `src/assistant/knowledge_graph.py`:
13 entities and 16 relations.

The following Cypher traversed one to three relation hops from NLR:

```cypher
MATCH p=(n:EnergyEntity {name:'NLR'})-[:RELATES_TO*1..3]->(target)
RETURN [node IN nodes(p) | node.name] AS path,
       [edge IN relationships(p) | edge.kind] AS relations
ORDER BY length(p)
LIMIT 5
```

The query returned, among others, `NLR -> NSRDB -> GNN-Transformer ->
CVaR-MPC` and `NLR -> NSRDB -> GNN-Transformer -> DRO-MPC`, confirming
multi-hop loading and traversal. The container was stopped after this local
one-shot run; this is not a hosted Neo4j service or an MCP backend change.
