import React, { useState } from "react";
import { Download, FileText, ScanLine, Settings2 } from "lucide-react";
import "./report.css";

async function readTeeth(file, study, orientation) {
  if (!file?.size) return [];
  if (file.size > 5000000)
    throw Error("Choose a single Supervisely annotation under 5 MB.");
  const data = JSON.parse(await file.text());
  if (
    data.size?.width !== study.w ||
    data.size?.height !== study.h ||
    !Array.isArray(data.objects)
  )
    throw Error("The annotation must match the original X-ray dimensions.");
  const teeth = data.objects.filter((o) =>
    ["17", "32"].includes(String(o.classTitle)),
  );
  if (!teeth.length || teeth.length > 2)
    throw Error("Expected one or two Universal lower third molars (17 or 32).");
  return teeth.map((t) => {
    const outline = t.points?.exterior;
    if (
      !Array.isArray(outline) ||
      outline.length < 3 ||
      outline.some(
        (p) =>
          !Array.isArray(p) || p.length !== 2 || !p.every(Number.isInteger),
      )
    )
      throw Error("Expected a polygon for each tooth.");
    if (String(outline[0]) === String(outline.at(-1))) outline.pop();
    if (orientation !== "unknown") {
      const patientLeft =
        outline[0][0] < Math.floor(study.w / 2) === (orientation === "left");
      if (patientLeft !== (String(t.classTitle) === "17"))
        throw Error(
          "The tooth numbers disagree with the selected orientation. Check the file and side markers.",
        );
    }
    return { outline };
  });
}

function Sheet({ url, study, retry }) {
  const [failed, setFailed] = useState(false);
  if (failed)
    return (
      <p role="alert">
        Report preview unavailable.{" "}
        <button
          onClick={() => {
            setFailed(false);
            retry();
          }}
        >
          Retry
        </button>
      </p>
    );
  const r = study.result;
  return (
    <>
      <a className="sheet-full" href={url} target="_blank" rel="noreferrer">
        <img
          alt="NeuroDent study report with annotated panorama, morphology and projected gaps"
          src={url}
          onError={() => setFailed(true)}
        />
      </a>
      <div className="sheet-mobile">
        <div className="sheet-banner">
          <b>Dental nerve mapping</b>
          <br />
          Study {study.code} · {study.date.slice(0, 10)}
        </div>
        {[
          [16, 176, 1080, 485, "Annotated panorama"],
          [1110, 472, 474, 189, "Projected distances"],
          [1110, 176, 474, 284, "Result summary"],
          [1110, 673, 474, 183, "Trace quality"],
          [1110, 868, 474, 200, "Risk limitations"],
          [16, 673, 352, 183, "Canal segmentation"],
          [380, 673, 352, 183, "Wisdom teeth"],
          [744, 673, 352, 183, "Centerlines"],
        ].map(([x, y, w, h, alt]) => (
          <a
            href={url}
            key={alt}
            target="_blank"
            rel="noreferrer"
            style={{ aspectRatio: w + "/" + h }}
          >
            <img
              src={url}
              alt={alt}
              onError={() => setFailed(true)}
              style={{
                width: 160000 / w + "%",
                left: (-100 * x) / w + "%",
                top: (-100 * y) / h + "%",
              }}
            />
          </a>
        ))}
        <table>
          <caption>Morphological analysis · {r.bilateral[0].unit}</caption>
          <thead>
            <tr>
              <th>Parameter</th>
              {r.bilateral.map((row) => (
                <th key={row.side}>{row.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries({
              length: "Length",
              mean_width: "Mean width",
              min_width: "Min width",
              max_width: "Max width",
              area: "Area (" + r.bilateral[0].unit + "²)",
              perimeter: "Perimeter",
              tortuosity: "Tortuosity",
              curvature: "Curvature (1/" + r.bilateral[0].unit + ")",
            }).map(([k, label]) => (
              <tr key={k}>
                <td>{label}</td>
                {r.bilateral.map((row) => (
                  <td key={row.side}>
                    {row[k]?.toFixed(k === "curvature" ? 4 : 2) ?? "—"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function StudyReport({
  study,
  wisdomModel,
  source,
  save,
  busy,
  edit,
  outline,
  retry,
}) {
  const r = study.result;
  const [detecting, setDetecting] = useState(false);
  const needsDetection = wisdomModel && wisdomModel !== r.wisdom_model;
  const teeth = r.wisdom || [];
  const [settings, show] = useState(!r.report_version);
  const [error, warn] = useState("");
  async function submit(e) {
    e.preventDefault();
    warn("");
    const f = new FormData(e.currentTarget);
    const orientation = f.get("orientation");
    try {
      const imported = await readTeeth(f.get("labels"), study, orientation);
      if (
        imported.length &&
        !confirm(
          "Confirm this file belongs to this X-ray and uses Universal tooth numbers 17 and 32. Imported outlines replace any on the same side.",
        )
      )
        return;
      save({
        orientation,
        mm_per_px: f.get("scale") ? Number(f.get("scale")) : null,
        imported,
      });
    } catch (err) {
      warn(err.message);
    }
  }
  return (
    <div className="study-sheet">
      <div className="sheet-actions">
        <button onClick={edit}>
          <ScanLine />
          Review tracing
        </button>
        {wisdomModel && (
          <button
            className={needsDetection ? "detect-teeth" : ""}
            disabled={busy}
            onClick={() => {
              setDetecting(true);
              save({ detect: true });
            }}
          >
            {detecting && busy ? "Detecting…" : "Detect wisdom teeth"}
          </button>
        )}
        <button onClick={outline} disabled={busy}>
          Outline tooth
        </button>
        <button onClick={() => show(!settings)}>
          <Settings2 />
          Calibration &amp; import
        </button>
        {r.report_version && (
          <>
            <a download href={source("report")}>
              <Download />
              Report PNG
            </a>
            <a download href={source("pdf")}>
              <FileText />
              Report PDF
            </a>
          </>
        )}
      </div>
      {needsDetection && (
        <div className="tooth-notice">
          Select <b>Detect wisdom teeth</b> to measure gaps on this saved scan.
          Your canal trace and any manual or imported teeth will be kept.
        </div>
      )}
      {r.wisdom_model && (
        <div role="status" className="tooth-notice">
          <div className="tooth-readings">
            {["image left", "image right"].map((side, i) => {
              const g = teeth.find((t) => t.side === side);
              const label = r.bilateral?.[i]?.label || side;
              return (
                <span key={side}>
                  <b>{label}</b> ·{" "}
                  {g ? g.source || "Manual" : "No accepted candidate"}
                  {g && (
                    <strong>
                      {g.distance_px == null
                        ? "Canal trace needed"
                        : g.distance_px === 0
                          ? "0 px · Projected overlap"
                          : g.distance_mm != null
                            ? g.distance_mm.toFixed(2) +
                              " mm · " +
                              g.distance_px.toFixed(2) +
                              " px"
                            : g.distance_px.toFixed(2) + " px"}
                    </strong>
                  )}
                </span>
              );
            })}
          </div>
          <small>
            Verify each red outline and canal trace.{" "}
            {teeth.length < 2 ? "Outline any missed tooth manually. " : ""}A
            zero gap means the outlines overlap in the image. Actual nerve
            contact cannot be determined.
          </small>
        </div>
      )}
      {settings && (
        <form className="sheet-form" onSubmit={submit}>
          <label>
            Left edge of X-ray
            <select
              className="input"
              name="orientation"
              defaultValue={r.orientation || "unknown"}
            >
              <option value="unknown">Orientation unconfirmed</option>
              <option value="right">Patient right (R)</option>
              <option value="left">Patient left (L)</option>
            </select>
          </label>
          <label>
            Verified image scale (mm/px)
            <input
              name="scale"
              className="input"
              type="number"
              min="0.000001"
              max="10"
              step="any"
              placeholder="Blank for pixels"
              defaultValue={r.mm_per_px ?? ""}
            />
          </label>
          <label>
            Matching Supervisely JSON (optional)
            <input type="file" className="input" name="labels" accept=".json" />
          </label>
          <button className="primary" disabled={busy}>
            {busy ? "Preparing…" : "Generate report"}
          </button>
          <small>
            Check the R/L markers. Only enter a verified scale for this image.
            Projected millimeters do not establish surgical clearance. Import
            uses Universal teeth 17 and 32. Confirm the outlines visually.
          </small>
          {error && <p role="alert">{error}</p>}
        </form>
      )}
      {r.report_version ? (
        <Sheet study={study} url={source("report")} retry={retry} />
      ) : (
        <p>
          Generate the new report from your saved traces. Both settings are
          optional.
        </p>
      )}
    </div>
  );
}
