# LearnFlow AI - Generate Mindmap Skill
# Generates interactive mind maps from concepts using Mermaid.js

import json
from collections import defaultdict
from typing import Any

from src.shared import get_logger
from src.shared.exceptions import SkillExecutionError
from src.skills.generate_mindmap.models import (
    GenerateMindmapInput,
    MindmapEdge,
    MindmapNode,
)

logger = get_logger("generate_mindmap")


class MindmapGenerationError(SkillExecutionError):
    """Mind map generation specific error."""


class MindmapGenerator:
    """Generates interactive mind maps from concepts using Mermaid.js."""

    MINDMAP_PROMPT = """You are an expert at creating educational mind maps from learning concepts.

Source: {source_title}
Style: {style}
Max Depth: {max_depth}

Instructions:
1. Create a hierarchical mind map from the provided concepts
2. Identify the central/main concept as the root
3. Organize concepts by their relationships (parent-child, sibling, prerequisite)
4. Limit depth to {max_depth} levels
5. Use clear, concise labels
6. Include meaningful relationship labels on edges
7. Output valid Mermaid.js mindmap syntax

Concepts:
{concepts_text}

Output format (JSON):
{{
  "mermaid_code": "mindmap\\n  root((Main Concept))\\n    branch1[Branch 1]\\n      leaf1[Leaf 1]\\n      leaf2[Leaf 2]\\n    branch2[Branch 2]",
  "nodes": [
    {{"id": "root", "label": "Main Concept", "parent_id": null, "level": 0, "concept_id": "uuid"}},
    {{"id": "branch1", "label": "Branch 1", "parent_id": "root", "level": 1, "concept_id": "uuid"}}
  ],
  "edges": [
    {{"source": "root", "target": "branch1", "label": "includes"}},
    {{"source": "branch1", "target": "leaf1", "label": "has"}}
  ],
  "metadata": {{"style": "hierarchical", "max_depth": 4}}
}}"""

    def __init__(self):
        self.model_gateway = None

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    def _build_concept_hierarchy(self, concepts: list[dict]) -> dict[str, Any]:
        """Build hierarchy from concepts with relationships."""
        # Create lookup maps
        concept_map = {c.get("id"): c for c in concepts}
        id_to_name = {c.get("id"): c.get("name") for c in concepts}

        # Find root concept (highest mastery or first concept)
        root = max(concepts, key=lambda c: c.get("mastery_score", 0)) if concepts else None
        root_id = root.get("id") if root else (concepts[0].get("id") if concepts else "root")

        # Build hierarchy using relationships
        children = defaultdict(list)
        parents = {}

        for concept in concepts:
            cid = concept.get("id")
            rels = concept.get("relationships", {})
            for related_id, rel_type in rels.items():
                if rel_type in ["parent", "prerequisite", "contains", "part_of"]:
                    children[related_id].append(cid)
                    parents[cid] = related_id
                elif rel_type in ["child", "contains", "example"]:
                    children[cid].append(related_id)
                    parents[related_id] = cid

        # Find root (concept with no parent)
        if root_id not in parents:
            root_id = root_id
        else:
            # Traverse up to find root
            current = root_id
            while current in parents:
                current = parents[current]
            root_id = current

        return {
            "root_id": root_id,
            "children": children,
            "parents": parents,
            "id_to_name": id_to_name,
            "concept_map": concept_map,
        }

    async def generate(self, input_data: dict) -> dict:
        """Generate mind map from concepts."""
        logger.info("Generating mind map from concepts")

        try:
            GenerateMindmapInput(**input_data)

            concepts = input_data.get("concepts", [])
            if not concepts:
                raise ValueError("No concepts provided for mind map generation")

            source_title = input_data.get("source_title", "Untitled Source")
            style = input_data.get("style", "hierarchical")
            max_depth = input_data.get("max_depth", 4)
            model_id = input_data.get("model_id", "gpt-4o-mini")

            # Build hierarchy
            self._build_concept_hierarchy(concepts)

            # Prepare concepts text for prompt
            concepts_text = ""
            for concept in concepts:
                cid = concept.get("id", "")
                name = concept.get("name", "")
                definition = concept.get("definition", "")
                relationships = concept.get("relationships", {})
                concepts_text += f"\n--- Concept {cid}: {name} ---\n"
                concepts_text += f"Definition: {definition}\n"
                if relationships:
                    concepts_text += f"Relationships: {json.dumps(relationships)}\n"

            # Build prompt
            prompt = self.MINDMAP_PROMPT.format(
                source_title=source_title,
                style=style,
                max_depth=max_depth,
                concepts_text=concepts_text,
            )

            # Call ModelGateway
            model_gateway = self._get_model_gateway()
            logger.info("Requesting mind map generation", model=model_id, concepts=len(concepts))

            messages = [
                {
                    "role": "system",
                    "content": "You are an expert at creating educational mind maps. Output only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ]

            result = await model_gateway.complete(
                messages=messages,
                capability="text-gen/standard",
                model=model_id,
                temperature=0.3,
                max_tokens=4000,
            )

            # Parse JSON response
            try:
                parsed = json.loads(result.content)
            except json.JSONDecodeError as e:
                logger.error(
                    "Failed to parse mind map JSON", error=str(e), content=result.content[:500]
                )
                if "```json" in result.content:
                    json_str = result.content.split("```json")[1].split("```")[0]
                    parsed = json.loads(json_str)
                else:
                    raise MindmapGenerationError(f"Failed to parse mind map JSON: {e!s}")

            # Validate and enhance output
            mermaid_code = parsed.get("mermaid_code", "")
            nodes = parsed.get("nodes", [])
            edges = parsed.get("edges", [])

            # Validate mermaid code
            if not mermaid_code:
                # Generate basic mermaid from nodes/edges
                mermaid_code = self._generate_mermaid_from_structure(nodes, edges)

            # Validate nodes/edges
            validated_nodes = []
            for node in nodes:
                if isinstance(node, dict) and "id" in node and "label" in node:
                    validated_nodes.append(
                        MindmapNode(
                            id=node["id"],
                            label=node["label"],
                            parent_id=node.get("parent_id"),
                            level=node.get("level", 0),
                            concept_id=node.get("concept_id"),
                        )
                    )

            validated_edges = []
            for edge in edges:
                if isinstance(edge, dict) and "source" in edge and "target" in edge:
                    validated_edges.append(
                        MindmapEdge(
                            source=edge["source"],
                            target=edge["target"],
                            label=edge.get("label"),
                        )
                    )

            # Generate SVG if requested (placeholder)
            # In production, would use mermaid-cli or similar to render SVG

            logger.info(
                "Mind map generation completed",
                nodes=len(validated_nodes),
                edges=len(validated_edges),
            )

            return {
                "mermaid_code": mermaid_code,
                "svg_output": None,
                "nodes": [n.model_dump() for n in validated_nodes],
                "edges": [e.model_dump() for e in validated_edges],
                "metadata": {
                    "style": style,
                    "max_depth": max_depth,
                    "node_count": len(validated_nodes),
                    "edge_count": len(validated_edges),
                },
            }

        except Exception as e:
            logger.error("Mind map generation failed", error=str(e))
            raise MindmapGenerationError(f"Mind map generation failed: {e!s}")

    def _get_model_gateway(self):
        if self.model_gateway is None:
            from src.infrastructure.ai.model_gateway import get_model_gateway

            self.model_gateway = get_model_gateway()
        return self.model_gateway

    def _generate_mermaid_from_structure(self, nodes: list[dict], edges: list[dict]) -> str:
        """Generate Mermaid code from node/edge structure."""
        if not nodes:
            return "mindmap\n  root((No Content))"

        # Find root node
        node_map = {n["id"]: n for n in nodes}
        children = defaultdict(list)
        parents = set()

        for edge in edges:
            children[edge["source"]].append(edge["target"])
            parents.add(edge["target"])

        # Find root (node with no parent)
        root = None
        for node in nodes:
            if node["id"] not in parents:
                root = node["id"]
                break

        if not root:
            root = nodes[0]["id"] if nodes else "root"

        # Build mermaid recursively
        def build_mermaid(node_id: str, level: int = 0) -> str:
            node = node_map.get(node_id)
            if not node:
                return ""

            label = node["label"].replace("(", "\\(").replace(")", "\\)")
            indent = "  " * level
            mermaid = f"{indent}{node_id}(({label}))"

            for child_id in children.get(node_id, []):
                mermaid += "\n" + build_mermaid(child_id, level + 1)

            return mermaid

        mermaid = "mindmap\n"
        mermaid += build_mermaid(root)
        return mermaid


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    generator = MindmapGenerator()
    return await generator.generate(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        test_input = {
            "concepts": [
                {
                    "id": "c1",
                    "name": "Machine Learning",
                    "definition": "AI that learns from data",
                    "relationships": {"c2": "contains", "c3": "contains"},
                    "mastery_score": 0.8,
                },
                {
                    "id": "c2",
                    "name": "Supervised Learning",
                    "definition": "Learning with labeled data",
                    "relationships": {"c1": "part_of"},
                    "mastery_score": 0.7,
                },
                {
                    "id": "c3",
                    "name": "Unsupervised Learning",
                    "definition": "Learning from unlabeled data",
                    "relationships": {"c1": "part_of"},
                    "mastery_score": 0.6,
                },
            ],
            "source_title": "Introduction to Machine Learning",
            "style": "hierarchical",
            "max_depth": 3,
            "model_id": "gpt-4o-mini",
        }
        try:
            result = await execute(test_input)
            print(f"Mermaid Code:\n{result['mermaid_code']}")
            print(f"Nodes: {len(result['nodes'])}")
            print(f"Edges: {len(result['edges'])}")
        except Exception as e:
            print(f"Error: {e}")

    asyncio.run(test())
