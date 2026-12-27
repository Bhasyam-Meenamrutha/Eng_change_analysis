import { useCallback, useEffect, useRef, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Segmented,
  Select,
  Slider,
  Table,
  Tag,
  Tree,
  notification,
} from "antd";
import {
  AimOutlined,
  CheckOutlined,
  CloseOutlined,
  EditOutlined,
  EyeOutlined,
  ReloadOutlined,
  ToolOutlined,
} from "@ant-design/icons";
import {
  applyCadFix,
  fetchGlbBlobUrl,
  fetchHeatmapJson,
  getCadAnalysis,
  listCadParts,
  runCadAnalysis,
} from "../services/cadApi";
import TypingIndicator from "./TypingIndicator";

const STATUS_COLOR = {
  PASS: "success",
  WARNING: "warning",
  CRITICAL: "error",
};

const SCENARIO_LABELS = {
  splitter_into_splash_shield: "Splitter → Splash Shield Clash",
  intake_duct_into_grille: "Intake Duct → Front Grille Clash",
  side_skirt_into_splash_shield: "Side Skirt → Splash Shield Clash",
};

function mmToBabylonVec(pt) {
  // Matches cad_engine/exporter.py: (x, z, y) * 0.001
  return { x: pt[0] * 0.001, y: pt[2] * 0.001, z: pt[1] * 0.001 };
}

function canUseWebGL() {
  try {
    const testCanvas = document.createElement("canvas");
    return Boolean(
      testCanvas.getContext("webgl2") || testCanvas.getContext("webgl")
    );
  } catch {
    return false;
  }
}

export default function BabylonCadViewer({
  initialPartId = "PART-FSP-003",
  initialAnalysisId = null,
  readOnly = false,
  compact = false,
  onAnalysisChange,
  onFixDecision,
}) {
  const canvasRef = useRef(null);
  const sceneRef = useRef(null);
  const engineRef = useRef(null);
  const cameraRef = useRef(null);
  const meshMapRef = useRef({});
  const witnessLinesRef = useRef([]);
  const blobUrlRef = useRef(null);

  const [parts, setParts] = useState([]);
  const [scenarios, setScenarios] = useState({});
  const [selectedPartId, setSelectedPartId] = useState(initialPartId);
  const [params, setParams] = useState({});
  const [analysis, setAnalysis] = useState(null);
  const [heatmap, setHeatmap] = useState(null);
  const [displayMode, setDisplayMode] = useState("heatmap");
  const [hiddenParts, setHiddenParts] = useState([]);
  const [isolatedPart, setIsolatedPart] = useState(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [errorText, setErrorText] = useState("");
  const [webglSupported] = useState(() => canUseWebGL());
  const [api, contextHolder] = notification.useNotification();

  const applyDisplayModeToScene = useCallback(
    (mode, hiddenList, isoId, modifiedId) => {
      const meshMap = meshMapRef.current;
      Object.entries(meshMap).forEach(([pid, mesh]) => {
        const visible = isoId ? pid === isoId : !hiddenList.includes(pid);
        mesh.isVisible = visible;
        const mat = mesh.material;
        if (!mat) return;
        mat.wireframe = mode === "wireframe";
        if (mode === "xray") {
          mat.alpha = pid === modifiedId ? 1.0 : 0.25;
        } else {
          mat.alpha = 1.0;
        }
        // GLB COLOR_0 holds true heatmap ramp; use vertex colors in heatmap/xray, neutral tint in shaded
        if (typeof mesh.useVertexColors !== "undefined") {
          mesh.useVertexColors = mode === "heatmap" || mode === "xray";
        }
      });
    },
    []
  );

  const loadAnalysisAssets = useCallback(
    async (res, hm) => {
      if (!webglSupported || !canvasRef.current) return;
      const [{ Engine, Scene, ArcRotateCamera, Vector3, HemisphericLight, Color4, Color3, MeshBuilder, SceneLoader }] =
        await Promise.all([import("@babylonjs/core"), import("@babylonjs/loaders/glTF")]);

      if (engineRef.current) {
        engineRef.current.dispose();
        engineRef.current = null;
      }
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
        blobUrlRef.current = null;
      }

      const canvas = canvasRef.current;
      const engine = new Engine(canvas, true, { preserveDrawingBuffer: true });
      const scene = new Scene(engine);
      scene.clearColor = new Color4(0.95, 0.96, 0.98, 1);

      const camera = new ArcRotateCamera(
        "cadCam",
        Math.PI * 0.28,
        Math.PI * 0.36,
        5.8,
        new Vector3(0.4, 0.3, 0),
        scene
      );
      camera.attachControl(canvas, true);
      camera.wheelDeltaPercentage = 0.02;
      camera.minZ = 0.05;

      const light1 = new HemisphericLight("hemi1", new Vector3(0.5, 1, 0.3), scene);
      light1.intensity = 1.1;
      const light2 = new HemisphericLight("hemi2", new Vector3(-0.5, -0.6, -0.3), scene);
      light2.intensity = 0.45;

      const blobUrl = await fetchGlbBlobUrl(res.analysis_id);
      blobUrlRef.current = blobUrl;
      await SceneLoader.AppendAsync("", blobUrl, scene, null, ".glb");

      const meshMap = {};
      scene.meshes.forEach((m) => {
        if (m.name && m.name.startsWith("PART-")) {
          meshMap[m.name] = m;
          m.useVertexColors = true;
        }
      });
      meshMapRef.current = meshMap;

      // Witness-point lines connecting exact closest points (p1, p2)
      const witnessLines = [];
      (hm?.witness_segments || []).forEach((seg) => {
        const pa = mmToBabylonVec(seg.point_a);
        const pb = mmToBabylonVec(seg.point_b);
        const line = MeshBuilder.CreateLines(
          `witness-${seg.neighbor_part_id}`,
          {
            points: [
              new Vector3(pa.x, pa.y, pa.z),
              new Vector3(pb.x, pb.y, pb.z),
            ],
          },
          scene
        );
        line.color =
          seg.status === "CRITICAL"
            ? new Color3(0.9, 0.14, 0.14)
            : seg.status === "WARNING"
            ? new Color3(0.95, 0.6, 0.1)
            : new Color3(0.09, 0.47, 1.0);
        witnessLines.push(line);
      });
      witnessLinesRef.current = witnessLines;

      sceneRef.current = scene;
      engineRef.current = engine;
      cameraRef.current = camera;

      applyDisplayModeToScene(
        displayMode,
        hiddenParts,
        isolatedPart,
        res.modified_part_id
      );

      engine.runRenderLoop(() => {
        scene.render();
      });
    },
    [webglSupported, displayMode, hiddenParts, isolatedPart, applyDisplayModeToScene]
  );

  // Sync display mode / visibility changes without reloading GLB
  useEffect(() => {
    if (analysis) {
      applyDisplayModeToScene(
        displayMode,
        hiddenParts,
        isolatedPart,
        analysis.modified_part_id
      );
    }
  }, [displayMode, hiddenParts, isolatedPart, analysis, applyDisplayModeToScene]);

  // Dispose Babylon engine & blob URL cleanly on unmount
  useEffect(() => {
    const onResize = () => engineRef.current?.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      if (engineRef.current) {
        engineRef.current.dispose();
        engineRef.current = null;
      }
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
        blobUrlRef.current = null;
      }
    };
  }, []);

  const executeAnalysis = useCallback(
    async (partId, nextParams = null) => {
      setRunning(true);
      setErrorText("");
      try {
        const res = await runCadAnalysis({
          partId,
          parameters: nextParams,
          includeFixSuggestions: true,
        });
        const hm = await fetchHeatmapJson(res.analysis_id);
        setAnalysis(res);
        setHeatmap(hm);
        setParams(res.parameters_applied || {});
        onAnalysisChange?.(res);
        await loadAnalysisAssets(res, hm);
      } catch (err) {
        setErrorText(err.message || "CAD analysis failed.");
      } finally {
        setRunning(false);
        setLoading(false);
      }
    },
    [loadAnalysisAssets, onAnalysisChange]
  );

  // Initial load
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await listCadParts();
        if (!active) return;
        setParts(data.parts || []);
        setScenarios(data.scenarios || {});

        if (initialAnalysisId) {
          const existing = await getCadAnalysis(initialAnalysisId);
          const hm = await fetchHeatmapJson(existing.analysis_id);
          if (!active) return;
          setSelectedPartId(existing.modified_part_id);
          setParams(existing.parameters_applied || {});
          setAnalysis(existing);
          setHeatmap(hm);
          onAnalysisChange?.(existing);
          await loadAnalysisAssets(existing, hm);
          setLoading(false);
        } else {
          await executeAnalysis(initialPartId, null);
        }
      } catch (err) {
        if (!active) return;
        setErrorText(err.message || "Could not load CAD parts.");
        setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handlePartChange = (nextPartId) => {
    setSelectedPartId(nextPartId);
    setIsolatedPart(null);
    executeAnalysis(nextPartId, null);
  };

  const handleScenario = (scenarioKey) => {
    const sc = scenarios[scenarioKey];
    if (!sc) return;
    setSelectedPartId(sc.part_id);
    setParams(sc.parameters);
    setIsolatedPart(null);
    executeAnalysis(sc.part_id, sc.parameters);
  };

  const handleResetView = async () => {
    if (!cameraRef.current) return;
    const { Vector3 } = await import("@babylonjs/core");
    cameraRef.current.alpha = Math.PI * 0.28;
    cameraRef.current.beta = Math.PI * 0.36;
    cameraRef.current.radius = 5.8;
    cameraRef.current.target = new Vector3(0.4, 0.3, 0);
  };

  const handleFocusPair = async (pair) => {
    if (!cameraRef.current) return;
    const { Vector3 } = await import("@babylonjs/core");
    const pa = mmToBabylonVec(pair.witness_point_a);
    const pb = mmToBabylonVec(pair.witness_point_b);
    cameraRef.current.target = new Vector3(
      (pa.x + pb.x) / 2,
      (pa.y + pb.y) / 2,
      (pa.z + pb.z) / 2
    );
    cameraRef.current.radius = 1.65;
  };

  const handlePreviewFix = async (suggestion) => {
    if (!analysis) return;
    setRunning(true);
    setErrorText("");
    try {
      const fixed = await applyCadFix(analysis.analysis_id, suggestion.suggestion_id);
      const hm = await fetchHeatmapJson(fixed.analysis_id);
      setAnalysis(fixed);
      setHeatmap(hm);
      setParams(fixed.parameters_applied || {});
      onAnalysisChange?.(fixed);
      await loadAnalysisAssets(fixed, hm);
      api.success({
        message: "Fix preview loaded",
        description: `Projected clash volume: ${fixed.max_clash_volume_mm3} mm³ (${fixed.overall_status}).`,
        className: "customNotificationIcon",
      });
    } catch (err) {
      setErrorText(err.message || "Could not preview fix.");
    } finally {
      setRunning(false);
    }
  };

  const handleHitlDecision = (suggestion, decision) => {
    onFixDecision?.({
      analysis_id: analysis?.analysis_id,
      suggestion_id: suggestion.suggestion_id,
      decision,
      parameter_changes: suggestion.parameter_changes,
    });
    api.info({
      message: `Fix ${decision}`,
      description: `${suggestion.suggestion_id} recorded for human-in-the-loop review.`,
      className: "infocustomNotificationIcon",
    });
  };

  const activeSpec = parts.find((p) => p.part_id === selectedPartId);

  const treeData = parts.map((p) => ({
    key: p.part_id,
    title: (
      <div className="flex items-center justify-between gap-2 w-full text-xs">
        <span className={p.part_id === selectedPartId ? "font-bold text-secondary" : ""}>
          {p.part_name}
        </span>
        <span className="flex gap-1">
          <Button
            size="small"
            type="text"
            aria-label={`Toggle ${p.part_name}`}
            icon={<EyeOutlined />}
            onClick={(e) => {
              e.stopPropagation();
              setIsolatedPart(null);
              setHiddenParts((prev) =>
                prev.includes(p.part_id)
                  ? prev.filter((id) => id !== p.part_id)
                  : [...prev, p.part_id]
              );
            }}
          />
          <Button
            size="small"
            type="text"
            aria-label={`Isolate ${p.part_name}`}
            icon={<AimOutlined />}
            onClick={(e) => {
              e.stopPropagation();
              setIsolatedPart((cur) => (cur === p.part_id ? null : p.part_id));
            }}
          />
        </span>
      </div>
    ),
  }));

  const pairColumns = [
    { title: "Neighbor Part", dataIndex: "neighbor_part_name", key: "neighbor_part_name" },
    {
      title: "Status",
      dataIndex: "status",
      key: "status",
      render: (s) => <Tag color={STATUS_COLOR[s] || "default"} className="m-0">{s}</Tag>,
    },
    {
      title: "Clash (mm³)",
      dataIndex: "clash_volume_mm3",
      key: "clash_volume_mm3",
    },
    {
      title: "Min Dist (mm)",
      dataIndex: "min_distance_mm",
      key: "min_distance_mm",
    },
    {
      title: "Focus",
      key: "focus",
      render: (_, rec) => (
        <Button size="small" icon={<AimOutlined />} onClick={() => handleFocusPair(rec)}>
          Focus
        </Button>
      ),
    },
  ];

  return (
    <Card
      className="border border-border rounded-lg shadow-sm"
      title={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-primary">
              Interactive 3D Car Design Viewer (Babylon.js)
            </span>
            {analysis && (
              <Tag color={STATUS_COLOR[analysis.overall_status] || "default"} className="m-0">
                {analysis.overall_status}
              </Tag>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {analysis && (
              <Tag className="custom-tag-style m-0 py-0.5 px-2 text-[11px]">
                {analysis.engine_backend === "opencascade"
                  ? "OpenCASCADE B-Rep"
                  : "Analytical Dev Fallback"}
              </Tag>
            )}
            <Button size="small" icon={<ReloadOutlined />} onClick={handleResetView}>
              Reset View
            </Button>
          </div>
        </div>
      }
    >
      {contextHolder}
      {errorText && <Alert type="error" showIcon message={errorText} className="mb-3" />}

      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <Segmented
          value={displayMode}
          onChange={setDisplayMode}
          options={[
            { label: "Heatmap", value: "heatmap" },
            { label: "Shaded", value: "shaded" },
            { label: "Wireframe", value: "wireframe" },
            { label: "X-Ray", value: "xray" },
          ]}
        />
        <div className="flex flex-wrap items-center gap-2">
          {!readOnly && (
            <Select
              size="small"
              placeholder="Load clash scenario..."
              aria-label="Clash scenario"
              style={{ width: 230 }}
              onChange={handleScenario}
              options={Object.keys(scenarios).map((k) => ({
                label: SCENARIO_LABELS[k] || k,
                value: k,
              }))}
            />
          )}
          <Select
            size="small"
            aria-label="Inspect vehicle part"
            value={selectedPartId}
            onChange={handlePartChange}
            disabled={readOnly}
            style={{ width: 190 }}
            options={parts.map((p) => ({ label: p.part_name, value: p.part_id }))}
          />
        </div>
      </div>

      {/* Main 3D Canvas + Sidebar */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 flex flex-col gap-2">
          <div
            className={`relative rounded-lg border border-border overflow-hidden bg-[#f2f5f9] ${
              compact ? "h-[320px]" : "h-[460px]"
            }`}
          >
            {loading && (
              <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-white/85">
                <TypingIndicator />
                <span className="text-xs text-muted">Loading 3D car assembly...</span>
              </div>
            )}
            {webglSupported ? (
              <canvas
                ref={canvasRef}
                className="w-full h-full block outline-none"
                aria-label="Babylon.js 3D vehicle canvas"
              />
            ) : (
              <div className="w-full h-full flex flex-col items-center justify-center p-6 text-center">
                <p className="text-sm font-semibold text-primary mb-1">
                  WebGL 3D rendering unavailable in this environment
                </p>
                <p className="text-xs text-muted mb-0">
                  Clash metrics, minimum-distance heatmap values, and automated fix suggestions
                  remain active below.
                </p>
              </div>
            )}
          </div>

          {/* Min-Distance Heatmap Legend */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] px-1">
            <div className="flex items-center gap-3">
              <span className="font-semibold text-primary">Min-Distance Heatmap:</span>
              <span className="flex items-center gap-1">
                <span className="w-3 h-3 rounded-sm bg-[#e62424] inline-block" />
                Clash (&le; 0 mm)
              </span>
              <span className="flex items-center gap-1">
                <span className="w-3 h-3 rounded-sm bg-[#f28a1a] inline-block" />
                Warning (&lt; {heatmap?.required_clearance_mm ?? 4.5} mm)
              </span>
              <span className="flex items-center gap-1">
                <span className="w-3 h-3 rounded-sm bg-[#1f9e6b] inline-block" />
                Safe (&ge; {heatmap?.required_clearance_mm ?? 4.5} mm)
              </span>
            </div>
            {analysis && (
              <span className="text-muted">
                Worst dist: <strong>{analysis.worst_min_distance_mm} mm</strong> · Max clash:{" "}
                <strong>{analysis.max_clash_volume_mm3} mm³</strong>
              </span>
            )}
          </div>
        </div>

        {/* Part Tree & Editable Parameter Sliders */}
        <div className="lg:col-span-4 flex flex-col gap-3">
          <div className="border border-border rounded-lg p-3 bg-white">
            <div className="text-xs font-bold text-primary mb-2">
              In-Scope Parts ({parts.length})
            </div>
            <Tree
              treeData={treeData}
              selectedKeys={[selectedPartId]}
              onSelect={(keys) => {
                if (keys[0] && !readOnly) handlePartChange(String(keys[0]));
              }}
            />
          </div>

          {!readOnly && activeSpec && (
            <div className="border border-border rounded-lg p-3 bg-white">
              <div className="text-xs font-bold text-primary mb-2">
                Parameters — {activeSpec.part_name}
              </div>
              {activeSpec.parameters.map((pspec) => (
                <div key={pspec.name} className="mb-2">
                  <div className="flex justify-between text-[11px] text-muted">
                    <span>{pspec.label}</span>
                    <span className="font-semibold text-primary">
                      {params[pspec.name] ?? pspec.default} {pspec.unit}
                    </span>
                  </div>
                  <Slider
                    min={pspec.min_value}
                    max={pspec.max_value}
                    step={pspec.step}
                    value={params[pspec.name] ?? pspec.default}
                    onChange={(val) =>
                      setParams((prev) => ({ ...prev, [pspec.name]: val }))
                    }
                  />
                </div>
              ))}
              <Button
                type="primary"
                block
                size="small"
                loading={running}
                icon={<ToolOutlined />}
                onClick={() => executeAnalysis(selectedPartId, params)}
              >
                Run Clash Check
              </Button>
            </div>
          )}
        </div>
      </div>

      {/* Clash Severity Table */}
      {analysis?.pairs?.length > 0 && (
        <div className="mt-4 custom-table-style">
          <div className="text-xs font-bold text-primary mb-2">Pair Clearance Results</div>
          <Table
            rowKey="neighbor_part_id"
            columns={pairColumns}
            dataSource={analysis.pairs}
            size="small"
            pagination={false}
            rowClassName="compact-row"
            scroll={{ x: true }}
          />
        </div>
      )}

      {/* HITL Automated Fix Suggestions */}
      {analysis?.fix_suggestions?.length > 0 && (
        <div className="mt-4 border border-secondary/35 bg-background3 rounded-lg p-3">
          <div className="text-xs font-bold text-primary mb-2">
            Automated Fix Suggestions (Human-in-the-Loop)
          </div>
          <div className="flex flex-col gap-2">
            {analysis.fix_suggestions.map((sug) => (
              <div
                key={sug.suggestion_id}
                className="bg-white border border-border rounded-lg p-2.5 flex flex-wrap items-center justify-between gap-2"
              >
                <div className="text-xs">
                  <div className="font-semibold text-primary">
                    #{sug.rank} · {sug.suggestion_id}{" "}
                    <Tag className="m-0 text-[10px]" color={sug.verified_by_occt ? "success" : "blue"}>
                      {sug.verified_by_occt ? "OCCT Verified" : "Analytical Verified"}
                    </Tag>
                  </div>
                  <div className="text-muted mt-0.5">{sug.rationale}</div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <Button
                    size="small"
                    type="primary"
                    loading={running}
                    onClick={() => handlePreviewFix(sug)}
                  >
                    Preview Fix
                  </Button>
                  {!readOnly && (
                    <>
                      <Button
                        size="small"
                        icon={<CheckOutlined />}
                        onClick={() => handleHitlDecision(sug, "accepted")}
                      >
                        Accept
                      </Button>
                      <Button
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => handleHitlDecision(sug, "modify_requested")}
                      >
                        Modify
                      </Button>
                      <Button
                        size="small"
                        danger
                        icon={<CloseOutlined />}
                        onClick={() => handleHitlDecision(sug, "rejected")}
                      >
                        Reject
                      </Button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {analysis?.manual_redesign_required && (
        <Alert
          type="warning"
          showIcon
          className="mt-3"
          message="Manual redesign required — no single-parameter fix satisfied required clearance within bounds."
        />
      )}
    </Card>
  );
}
