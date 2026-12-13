import React, { useState as state, useEffect as effect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Moon,
  Sun,
  Mail,
  LockKeyhole,
  Eye,
  EyeOff,
  ArrowRight,
  CircleHelp,
  ShieldCheck,
  X,
  UserRound,
  ScanLine,
  LogOut,
  Upload,
  Plus,
  Minus,
  RotateCcw,
  Download,
  MousePointer2,
  Trash2,
  ArrowLeft,
  ChevronRight,
  LoaderCircle,
  Activity,
  Layers,
  Scan,
  FileText,
  Check,
} from "lucide-react";
import { motion } from "framer-motion";
import Chart from "chart.js/auto";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./style.css";
async function api(path, data, method) {
  const multipart = data instanceof FormData;
  let r = await fetch("/api/" + path, {
    method: method || (data ? "POST" : "GET"),
    headers: multipart ? {} : { "Content-Type": "application/json" },
    body: multipart ? data : JSON.stringify(data),
  });
  if (r.status === 401 && path !== "login" && path !== "me") location.reload();
  if (!r.headers.get("content-type")?.includes("application/json")) {
    if (r.status === 413)
      throw Error("Upload exceeds the hosting provider’s limit.");
    throw Error("The API is unavailable. Wait a minute and try again.");
  }
  let json = await r.json();
  if (!r.ok)
    throw Error(
      typeof json.detail === "string"
        ? json.detail
        : "Check the information and try again.",
    );
  return json;
}
function App() {
  let [dark, D] = state(localStorage.dark === "true"),
    [user, U] = state(null),
    [modal, M] = state(""),
    [loading, L] = state(true);
  effect(() => {
    api("me")
      .then(U)
      .catch(() => {})
      .finally(() => L(false));
  }, []);
  return (
    <div className={dark ? "app dark" : "app"}>
      <header>
        <div className="brand">
          <svg width="42" height="42" viewBox="0 0 44 44" fill="none">
            <rect width="44" height="44" rx="13" fill="#2463f6" />
            <g stroke="white" strokeWidth="2.2" strokeLinecap="round">
              <path d="M22 12C15 7 7 12 11 22C13 27 13 35 17 34C20 33 19 24 22 24S24 34 27 34S31 26 33 21C36 12 30 8 25 11L20 14" />
            </g>
            <circle cx="22" cy="19" r="2" fill="#8ffaff" />
          </svg>
          Neuro<span>Dent</span>
        </div>
        <nav>
          <button
            aria-label="Toggle theme"
            onClick={() => {
              localStorage.dark = !dark;
              D(!dark);
            }}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <i />
          <button onClick={() => M("Help center")}>
            <CircleHelp />
            Help center
          </button>
          {user && (
            <button
              onClick={async () => {
                await api("logout", {});
                U(null);
              }}
            >
              <LogOut />
              Sign out
            </button>
          )}
        </nav>
      </header>
      {loading ? (
        <LoaderCircle className="animate-spin m-auto" />
      ) : user ? (
        <Workspace user={user} />
      ) : (
        <Auth {...{ U, M }} />
      )}
      <footer>
        <span>© 2026 NeuroDent</span>
        <span>
          <ShieldCheck />
          For research use only
        </span>
        <div>
          <button onClick={() => M("Privacy")}>Privacy</button>
          <button onClick={() => M("Terms of use")}>Terms of use</button>
        </div>
      </footer>
      {modal && (
        <div className="veil" onClick={() => M("")}>
          <section role="dialog" onClick={(e) => e.stopPropagation()}>
            <button
              className="float-right"
              aria-label="Close"
              onClick={() => M("")}
            >
              <X />
            </button>
            <h2>{modal}</h2>
            <p>
              {
                {
                  "Help center":
                    "Create an account with your email and a unique password, then upload a de-identified panoramic X-ray. Review the image or outline a canal manually. Run AI analysis to estimate the bony canal. Review the regions and the traced margins against the original before measuring. For account recovery, contact your local project administrator with your registered email.",
                  Privacy:
                    "Study images, measurements, annotations and reports are stored on this server under your account until you delete the study. Upload only de-identified scans you are authorized to use. Authentication uses an HTTP-only session cookie.",
                  "Terms of use":
                    "For authorized research with de-identified images only. Results are experimental and require expert verification. Never use this system to make treatment decisions or plan surgery.",
                  "Reset password":
                    "Ask your project administrator to verify your identity and reset your password using the account management command in the installation guide.",
                }[modal]
              }
            </p>
          </section>
        </div>
      )}
    </div>
  );
}
const slides = [
  [
    "Dental nerve mapping",
    "Trace the inferior alveolar canal on panoramic X-rays.",
  ],
  [
    "Anatomical landmarks",
    "Locate and review key mandibular reference points.",
  ],
  [
    "Morphological analysis",
    "Measure canal geometry and export research reports.",
  ],
];
function Auth({ U, M }) {
  let [create, C] = state(false),
    [show, S] = state(false),
    [error, E] = state(""),
    [busy, B] = state(false),
    [slide, T] = state(0);
  async function submit(e) {
    e.preventDefault();
    B(true);
    E("");
    try {
      U(
        await api(
          create ? "register" : "login",
          Object.fromEntries(new FormData(e.target)),
        ),
      );
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <main className="login">
      <motion.article
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div className="art">
          <div className="tag">
            <ScanLine /> OPG ANALYSIS
          </div>
          <div className="caption">
            <motion.div
              key={slide}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
            >
              <h2>{slides[slide][0]}</h2>
              <p>{slides[slide][1]}</p>
            </motion.div>
            <div className="dots">
              {slides.map(([name], i) => (
                <button
                  aria-label={name}
                  key={name}
                  className={i === slide ? "on" : ""}
                  onClick={() => T(i)}
                />
              ))}
            </div>
          </div>
        </div>
        <form onSubmit={submit} key={String(create)}>
          <h1>{create ? "Create account" : "Welcome back"}</h1>
          <p>
            {create
              ? "Set up your NeuroDent research workspace."
              : "Sign in to your NeuroDent workspace."}
          </p>
          {create && (
            <label>
              Full name
              <div className="input">
                <UserRound />
                <input
                  name="name"
                  required
                  maxLength="80"
                  placeholder="Enter your full name"
                />
              </div>
            </label>
          )}
          <label>
            Email address
            <div className="input">
              <Mail />
              <input
                type="email"
                autoComplete="email"
                name="email"
                placeholder="Enter your email"
                required
              />
            </div>
          </label>
          <label>
            Password
            <div className="input">
              <LockKeyhole />
              <input
                type={show ? "text" : "password"}
                name="password"
                autoComplete={create ? "new-password" : "current-password"}
                minLength={create ? 10 : 1}
                placeholder={
                  create ? "At least 10 characters" : "Enter your password"
                }
                required
              />
              <button
                type="button"
                aria-label="Show or hide password"
                onClick={() => S(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </div>
          </label>
          {!create && (
            <div className="remember">
              <label>
                <input type="checkbox" name="remember" />
                Remember me
              </label>
              <button type="button" onClick={() => M("Reset password")}>
                Forgot password?
              </button>
            </div>
          )}
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy}>
            {busy ? (
              <LoaderCircle className="animate-spin" />
            ) : create ? (
              "Create account"
            ) : (
              "Sign in"
            )}
            <ArrowRight />
          </button>
          <div className="switch">
            {create ? "Already have an account?" : "Don’t have an account?"}{" "}
            <button
              type="button"
              onClick={() => {
                C(!create);
                S(false);
                E("");
              }}
            >
              {create ? "Sign in" : "Create account"}
            </button>
          </div>
        </form>
      </motion.article>
    </main>
  );
}
function Workspace({ user }) {
  let [studies, A] = state([]),
    [item, I] = state(),
    [err, E] = state(""),
    [busy, B] = state(false);
  function run(fn) {
    E("");
    B(true);
    fn()
      .catch((e) => E(e.message))
      .finally(() => B(false));
  }
  effect(() => {
    if (err)
      document
        .querySelector('.desk [role="alert"]')
        ?.scrollIntoView({ block: "center" });
  }, [err]);
  const reload = () => api("studies").then(A);
  effect(() => run(reload), []);
  async function upload(e) {
    e.preventDefault();
    let data = new FormData(e.target);
    run(async () => {
      I(await api("studies", data));
      await reload();
    });
  }
  return (
    <main className="desk">
      {err && <p role="alert">{err}</p>}
      {item ? (
        <Viewer
          key={item.id}
          {...{ item, I, run, busy, user }}
          back={() =>
            run(async () => {
              await reload();
              I(null);
            })
          }
        />
      ) : (
        <>
          <h1>Study workspace</h1>
          <p>
            {user.name} ·{" "}
            {user.version
              ? "Model " + user.version
              : "Manual review available · Model weights not installed"}
          </p>
          <div className="grid md:grid-cols-[2fr_3fr] gap-6 mt-7">
            <section>
              <h2>New study</h2>
              <form onSubmit={upload}>
                <label>
                  Patient code
                  <input
                    className="input"
                    required
                    name="code"
                    pattern="[A-Za-z0-9_\x2D]{1,40}"
                    placeholder="De-identified ID"
                  />
                </label>
                <label className="drop">
                  <Upload /> Select panoramic X-ray
                  <input
                    type="file"
                    name="file"
                    required
                    accept=".png,.jpeg,.jpg,.dcm,.dicom,.tiff,.tif"
                  />
                </label>
                <p>
                  PNG, JPEG, TIFF or DICOM · Up to 25 MB. Remove identifiers
                  from the image before uploading.
                </p>
                <button disabled={busy} className="primary">
                  Open study <ArrowRight />
                </button>
              </form>
            </section>
            <section>
              <h2>Study history</h2>
              {studies.length ? (
                studies.map((s) => (
                  <button key={s.id} className="row" onClick={() => I(s)}>
                    <Scan />
                    {s.code}
                    <small>
                      {s.date} · {s.result?.source || "Uploaded"}
                    </small>
                    <ChevronRight />
                  </button>
                ))
              ) : (
                <p className="my-10">Your uploaded studies will appear here.</p>
              )}
            </section>
          </div>
        </>
      )}
    </main>
  );
}
function Plot({ values }) {
  let ref = useRef();
  effect(() => {
    let chart = new Chart(ref.current, {
      type: "line",
      data: {
        labels: values.map((_, i) => i + 1),
        datasets: [
          {
            label: "Width (px)",
            data: values,
            borderColor: "#347aff",
            pointRadius: 0,
          },
        ],
      },
      options: { animation: false },
    });
    return () => chart.destroy();
  }, [values]);
  return <canvas ref={ref} />;
}
function Viewer({ item: s, I, run, busy, user, back }) {
  let [z, Z] = state(1),
    [b, B] = state(100),
    [c, C] = state(100),
    [o, O] = state(85),
    [pan, P] = state([0, 0]),
    drag = useRef(),
    [layer, L] = state("overlay"),
    [mode, M] = state("Pan"),
    [pts, T] = state([]),
    [polygons, G] = state([]),
    [marks, K] = state([]),
    [revision, R] = state(0);
  let url = "/api/studies/" + s.id + "/",
    res = s.result,
    source = (k) => url + k + "?v=" + revision,
    edit = mode !== "Pan";
  function point(e) {
    let r = e.currentTarget.getBoundingClientRect(),
      p = [
        Math.round(((e.clientX - r.left) / r.width) * (s.w - 1)),
        Math.round(((e.clientY - r.top) / r.height) * (s.h - 1)),
      ];
    if (mode === "Canal") T([...pts, p]);
    else if (edit) K([...marks, { name: mode, xy: p }]);
    else {
      drag.current = [e.clientX - pan[0], e.clientY - pan[1]];
      e.currentTarget.setPointerCapture(e.pointerId);
    }
  }
  const resultPanel = useRef(null);
  function analyze(auto) {
    if (
      auto &&
      (pts.length || polygons.length) &&
      !confirm("Discard unsaved polygons and estimate the canal automatically?")
    )
      return;
    if (res && !confirm("Replace the current analysis and exports?")) return;
    run(async () => {
      I(
        await api(
          "studies/" + s.id + "/analyze",
          auto
            ? { marks }
            : { polygons: pts.length ? [...polygons, pts] : polygons, marks },
        ),
      );
      G([]);
      K([]);
      T([]);
      M("Pan");
      R(revision + 1);
      L("overlay");
      if (window.innerWidth < 1024)
        setTimeout(
          () =>
            resultPanel.current?.scrollIntoView({
              behavior: "smooth",
              block: "start",
            }),
          100,
        );
    });
  }
  return (
    <>
      <div className="flex items-center gap-4 mb-4">
        <button onClick={back}>
          <ArrowLeft />
          Studies
        </button>
        <h2>{s.code}</h2>
        <button
          className="ml-auto"
          aria-label="Delete study"
          disabled={busy}
          onClick={() =>
            confirm("Delete this study and all results permanently?") &&
            run(async () => {
              await api("studies/" + s.id, undefined, "DELETE");
              back();
            })
          }
        >
          <Trash2 />
        </button>
      </div>
      <div className="grid lg:grid-cols-[minmax(0,1fr)_330px] gap-5">
        <section>
          <div className="flex gap-4 flex-wrap items-center">
            <button onClick={() => Z(Math.max(0.5, z - 0.25))}>
              <Minus />
            </button>
            {z * 100}%
            <button onClick={() => Z(Math.min(6, z + 0.25))}>
              <Plus />
            </button>
            <button
              onClick={() => {
                P([0, 0]);
                B(100);
                C(100);
                Z(1);
                O(85);
              }}
            >
              <RotateCcw /> Reset
            </button>
            {res && (
              <select value={layer} onChange={(e) => L(e.target.value)}>
                {[
                  "overlay",
                  ...(res.regions ? ["regions"] : []),
                  ...(res.marks.length ? ["landmarks"] : []),
                  "path",
                  "mask",
                  "skeleton",
                  "original",
                ].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            )}
          </div>
          <div className="stage">
            <div
              style={{
                transform:
                  "translate(" +
                  pan[0] +
                  "px," +
                  pan[1] +
                  "px) scale(" +
                  z +
                  ")",
                position: "relative",
                width: "100%",
              }}
            >
              <img
                src={source("original")}
                style={{
                  width: "100%",
                  filter: "brightness(" + b + "%) contrast(" + c + "%)",
                }}
              />
              {res && layer !== "original" && (
                <img
                  className="absolute inset-0 w-full"
                  src={source(layer)}
                  style={{ opacity: o / 100 }}
                />
              )}
              <svg
                className="absolute inset-0 w-full h-full touch-none"
                style={{ cursor: edit ? "crosshair" : "grab" }}
                viewBox={"0 0 " + s.w + " " + s.h}
                preserveAspectRatio="none"
                onPointerDown={point}
                onPointerMove={(e) => {
                  if (drag.current)
                    P([
                      e.clientX - drag.current[0],
                      e.clientY - drag.current[1],
                    ]);
                }}
                onLostPointerCapture={() => (drag.current = null)}
                onPointerUp={() => (drag.current = null)}
              >
                {[...polygons, pts].map((a, i) => (
                  <polygon
                    key={i}
                    points={a.join(" ")}
                    fill="#00e5ff44"
                    stroke="cyan"
                    strokeWidth={s.w / 500}
                  />
                ))}
                {[...pts, ...marks.map((m) => m.xy)].map(([x, y], i) => (
                  <circle key={i} cx={x} cy={y} r={s.w / 250} fill="gold" />
                ))}
              </svg>
            </div>
          </div>
          <div className="grid sm:grid-cols-3 gap-4">
            {[
              ["Brightness", b, B],
              ["Contrast", c, C],
              ["Opacity", o, O],
            ].map(([n, v, set]) => (
              <label key={n}>
                {n} {v}%
                <input
                  className="block w-full mt-2"
                  type="range"
                  max={n === "Opacity" ? 100 : 200}
                  value={v}
                  onChange={(e) => set(+e.target.value)}
                />
              </label>
            ))}
          </div>
          {res && (
            <>
              <div className="result-panel" ref={resultPanel}>
                <h2>
                  {res.experimental
                    ? "Canal estimates"
                    : res.source + " measurements"}
                </h2>
                <p>{res.summary}</p>
                {res.experimental && (
                  <>
                    <p className="research-note">
                      {res.warning}{" "}
                      {res.regions.length === 1 &&
                        "An untraced side does not mean the canal is absent."}
                    </p>
                    <div className="flex flex-wrap gap-3 mt-4">
                      {["original", "regions", "mask", "path", "overlay"].map(
                        (k) => (
                          <button
                            key={k}
                            aria-pressed={layer === k}
                            onClick={() => {
                              L(k);
                              resultPanel.current
                                .closest("section")
                                .scrollIntoView({ behavior: "smooth" });
                            }}
                          >
                            {k === "regions" ? "AI regions" : k}
                          </button>
                        ),
                      )}
                    </div>
                    <p>
                      {res.regions
                        .map(
                          (row) =>
                            row.side +
                            " · " +
                            Math.round(row.region_score * 100) +
                            "%",
                        )
                        .join(" / ")}
                    </p>
                    <small>
                      Mean region scores are uncalibrated and do not measure
                      tracing accuracy.
                    </small>
                  </>
                )}
                <div className="totals">
                  <span>
                    Skeleton length
                    <strong>{res.total_graph_length_px.toFixed(1)} px</strong>
                  </span>
                  <span>
                    Mask area<strong>{res.area_px.toLocaleString()} px²</strong>
                  </span>
                  <span>
                    Length ratio
                    <strong>
                      {res.length_symmetry_ratio?.toFixed(3) ?? "N/A"}
                    </strong>
                  </span>
                </div>
              </div>
              {res.paths.map((p, i) => (
                <details key={i} open={i === 0}>
                  <summary>
                    Path {i + 1} · {p.side} · {p.length} px
                  </summary>
                  <Plot values={p.widths} />
                  {p.distances.map((d, j) => (
                    <p key={j}>
                      {d.name} to path · {d.distance_px} px
                    </p>
                  ))}
                  {Object.entries(p.metrics).map(([k, v]) => (
                    <p key={k}>
                      {k.replaceAll("_", " ")} · {v ?? "—"}
                    </p>
                  ))}
                </details>
              ))}
              {res.marks.map((m, i) => (
                <p key={i}>
                  {m.name} ({m.xy.join(", ")}){" "}
                  {m.confidence != null && Math.round(m.confidence * 100) + "%"}
                </p>
              ))}
            </>
          )}
        </section>
        <section>
          <h2>Analysis</h2>
          <button
            className="primary"
            disabled={busy || !user.version}
            onClick={() => analyze(true)}
          >
            <Activity />
            {busy ? "Working…" : "Run AI analysis"}
          </button>
          {user.version ? (
            <p>
              Experimental mandibular canal mapping. The OPG shows a bony canal,
              not the nerve itself. Verify every trace. Measurements use image
              pixels.
            </p>
          ) : (
            <p>
              This server has no active model. Manual analysis is available.
            </p>
          )}
          <label>
            Manual annotation
            <select
              className="input"
              value={mode}
              onChange={(e) => M(e.target.value)}
            >
              {["Pan", "Canal", ...user.labels].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <p>
            {mode === "Pan"
              ? "Drag to pan. Select Canal to outline a region."
              : mode === "Canal"
                ? "Click around the canal boundary, then close the polygon."
                : "Click to place a landmark."}
          </p>
          <div className="flex flex-wrap gap-4 my-4">
            <button
              disabled={pts.length < 3}
              onClick={() => {
                G([...polygons, pts]);
                T([]);
              }}
            >
              Close polygon
            </button>
            <button
              onClick={() =>
                pts.length
                  ? T(pts.slice(0, -1))
                  : marks.length
                    ? K(marks.slice(0, -1))
                    : G(polygons.slice(0, -1))
              }
            >
              Undo
            </button>
          </div>
          <p>
            {polygons.length} regions · {pts.length} vertices · {marks.length}{" "}
            landmarks
          </p>
          <button
            className="primary"
            disabled={
              busy ||
              (!polygons.length && !pts.length) ||
              (pts.length > 0 && pts.length < 3)
            }
            onClick={() => analyze(false)}
          >
            Measure tracing
          </button>
          {res && (
            <>
              <h2 className="mt-8">Exports</h2>
              <div className="flex flex-wrap gap-4 mt-4">
                {[
                  "PDF",
                  "CSV",
                  "JSON",
                  "annotated",
                  "original",
                  ...(res.source === "Manual" ? ["annotation"] : []),
                  "overlay",
                  "mask",
                  "skeleton",
                  ...(res.regions ? ["regions"] : []),
                  ...(res.marks.length ? ["landmarks"] : []),
                  "path",
                ].map((k) => (
                  <a download href={source(k.toLowerCase())} key={k}>
                    <Download />
                    {k}
                  </a>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
