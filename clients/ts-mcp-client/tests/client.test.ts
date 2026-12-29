import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { IndustrialKgApiError, IndustrialKgClient } from "../src/client.js";

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("IndustrialKgClient", () => {
  it("retrieves /health and parses graph counts", async () => {
    const calls: string[] = [];
    const client = new IndustrialKgClient({
      baseUrl: "http://localhost:8000/",
      fetchImpl: async (input) => {
        calls.push(String(input));
        return jsonResponse({
          status: "ok",
          service: "industrial-energy-cco-lpg-fabric",
          version: "1.1.0",
          nodes: 54,
          relationships: 60,
        });
      },
    });

    const res = await client.getHealth();
    assert.equal(calls[0], "http://localhost:8000/health");
    assert.equal(res.nodes, 54);
    assert.equal(res.relationships, 60);
  });

  it("sends Bearer JWT header and encodes asset_id query param", async () => {
    let seenAuth = "";
    let seenUrl = "";
    const client = new IndustrialKgClient({
      baseUrl: "http://localhost:8000",
      token: "jwt-sample-token",
      fetchImpl: async (input, init) => {
        seenUrl = String(input);
        const headers = init?.headers as Record<string, string>;
        seenAuth = headers.Authorization ?? "";
        return jsonResponse({
          asset: { canonicalAssetId: "AST-DE-401" },
          site: { siteCode: "SITE-DE-01" },
          components: [],
          suppliers: [],
          sensors: [],
          fault_events: [],
          caller_role: "Engineer",
        });
      },
    });

    const res = await client.getAssetLineage("AST-DE-401");
    assert.equal(seenUrl, "http://localhost:8000/v1/asset-lineage?asset_id=AST-DE-401");
    assert.equal(seenAuth, "Bearer jwt-sample-token");
    assert.equal(res.caller_role, "Engineer");
  });

  it("posts causal diagnose and partner export payloads cleanly", async () => {
    const seenMethods: string[] = [];
    const client = new IndustrialKgClient({
      baseUrl: "http://localhost:8000",
      token: "auditor-jwt",
      fetchImpl: async (input, init) => {
        seenMethods.push(`${init?.method} ${String(input)}`);
        if (String(input).endsWith("/v1/causal-diagnose")) {
          return jsonResponse({
            "@id": "urn:diag:1",
            "@type": ["prov:Entity", "ind:FaultSituation"],
            "prov:generatedAtTime": "2026-12-29T12:00:00Z",
            "prov:wasGeneratedBy": { "@type": "prov:Activity" },
            summary: "Reduced risk by 42.47%",
            root_cause_trace: {
              target_fault_id: "FLT-005",
              baseline_probability: 0.700206,
              root_causes: ["FLT-001", "FLT-003"],
              causal_chain_count: 2,
            },
            counterfactual_analysis: {
              do_intervention: ["FLT-002"],
              post_intervention_target_probability: 0.402814,
              relative_risk_reduction_pct: 42.47,
              estimated_cost_usd: 1450,
            },
          });
        }
        return jsonResponse({
          requested_by: "auditor",
          export: {
            audience_tier: "PARTNER",
            node_count: 27,
            relationship_count: 27,
            redacted_node_count: 27,
            zero_leak_audit: { passed: true, leak_count: 0, leaks: [] },
          },
        });
      },
    });

    const diag = await client.diagnoseCausalFault({
      target_fault_id: "FLT-005",
      mitigated_fault_ids: ["FLT-002"],
    });
    assert.equal(diag.root_cause_trace.causal_chain_count, 2);

    const exp = await client.requestPartnerExport({ audience: "PARTNER" });
    assert.equal(exp.export.zero_leak_audit.passed, true);
    assert.equal(seenMethods.length, 2);
  });

  it("raises IndustrialKgApiError on 403 Forbidden", async () => {
    const client = new IndustrialKgClient({
      baseUrl: "http://localhost:8000",
      token: "viewer-jwt",
      fetchImpl: async () =>
        jsonResponse({ detail: "Role 'Viewer' cannot access 'CLASSIFIED' asset" }, 403),
    });

    await assert.rejects(
      () => client.getAssetLineage("AST-CZ-900"),
      (err: unknown) => {
        assert.ok(err instanceof IndustrialKgApiError);
        assert.equal(err.status, 403);
        assert.match(err.detail, /CLASSIFIED/);
        return true;
      }
    );
  });

  it("translates NL2Query and verifies read_only_verified flag", async () => {
    const client = new IndustrialKgClient({
      baseUrl: "http://localhost:8000",
      token: "viewer-jwt",
      fetchImpl: async () =>
        jsonResponse({
          question: "Show total CO2 emissions by site",
          matched_intent: "site_emissions",
          read_only_verified: true,
          queries: { sparql: "SELECT ...", cypher: "MATCH ...", sql: "SELECT ..." },
          sparql_row_count: 3,
          sparql_rows: [],
        }),
    });

    const nl = await client.runNl2Query({ question: "Show total CO2 emissions by site" });
    assert.equal(nl.read_only_verified, true);
    assert.equal(nl.sparql_row_count, 3);
  });
});