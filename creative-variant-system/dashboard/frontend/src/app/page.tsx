"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Check, Edit2, AlertTriangle, EyeOff, Lock, ChevronRight, Image as ImageIcon } from "lucide-react";

export default function Home() {
  const [manifest, setManifest] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const creativeId = "testfile_2"; // Hardcoded for this demo phase

  useEffect(() => {
    fetchManifest();
  }, []);

  const fetchManifest = async () => {
    try {
      const res = await fetch(`http://localhost:8000/api/manifests/${creativeId}`);
      if (!res.ok) throw new Error("Manifest not found");
      const data = await res.json();
      setManifest(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const updateComponent = async (layerId: string, newSlot: string, newStatus: string) => {
    try {
      const res = await fetch(`http://localhost:8000/api/manifests/${creativeId}/components/${layerId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assigned_slot: newSlot, status: newStatus }),
      });
      if (res.ok) {
        fetchManifest(); // Reload to get fresh state
      }
    } catch (err) {
      console.error(err);
    }
  };

  const attemptLock = async () => {
    try {
      const res = await fetch(`http://localhost:8000/api/manifests/${creativeId}/lock`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmed_by: "Designer 1" }),
      });
      if (!res.ok) {
        const data = await res.json();
        alert(data.detail || "Error locking manifest");
      } else {
        alert("Manifest locked! Ready for render queue.");
        fetchManifest();
      }
    } catch (err) {
      console.error(err);
    }
  };

  const attemptUnlock = async () => {
    try {
      const res = await fetch(`http://localhost:8000/api/manifests/${creativeId}/unlock`, {
        method: "POST"
      });
      if (!res.ok) {
        alert("Error unlocking manifest");
      } else {
        alert("Manifest unlocked! You can now re-classify layers.");
        fetchManifest();
      }
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) return <div className="p-8 text-white">Loading Creative Dashboard...</div>;
  if (error) return <div className="p-8 text-red-400">Error: {error}. Is the backend running?</div>;
  if (!manifest) return null;

  const getStatusColor = (status: string) => {
    switch (status) {
      case "auto": return "bg-emerald-500/10 text-emerald-500 border-emerald-500/20";
      case "review": return "bg-amber-500/10 text-amber-500 border-amber-500/20";
      case "unclassified": return "bg-rose-500/10 text-rose-500 border-rose-500/20";
      case "decorative": return "bg-neutral-500/10 text-neutral-400 border-neutral-500/20";
      default: return "";
    }
  };

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100 p-8 font-sans">

      {/* Header */}
      <header className="flex items-center justify-between mb-8 pb-8 border-b border-neutral-800">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Creative Variant Room</h1>
          <div className="flex items-center gap-2 mt-2 text-sm text-neutral-400">
            <span className="font-mono text-xs">{manifest.source_file}</span>
            <span>•</span>
            <span>{manifest.artboard_width.toFixed(0)} × {manifest.artboard_height.toFixed(0)}px</span>
            <span>•</span>
            <span className={`px-2 py-0.5 rounded-full text-xs font-medium uppercase tracking-wider ${manifest.status === 'locked' ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' : 'bg-neutral-800'}`}>
              {manifest.status}
            </span>
          </div>
        </div>

        <div className="flex gap-4">
          <Link
            href="/review"
            className="flex items-center gap-2 px-6 py-2.5 bg-neutral-900 border border-neutral-700 text-white font-medium hover:bg-neutral-800 transition-colors rounded-lg"
          >
            Review Variants <ChevronRight className="w-4 h-4" />
          </Link>
          {manifest.status === 'locked' ? (
            <button
              onClick={attemptUnlock}
              className="flex items-center gap-2 px-6 py-2.5 bg-rose-500/10 text-rose-500 border border-rose-500/20 font-medium hover:bg-rose-500 hover:text-white transition-colors rounded-lg"
            >
              <Edit2 className="w-4 h-4" /> Unlock Manifest
            </button>
          ) : (
            <button
              onClick={attemptLock}
              className="flex items-center gap-2 px-6 py-2.5 bg-white text-black font-medium hover:bg-neutral-200 transition-colors shadow-lg shadow-white/5 rounded-lg"
            >
              <Check className="w-4 h-4" /> Lock Manifest
            </button>
          )}
        </div>
      </header>

      {/* Grid Layout */}
      <div className="grid grid-cols-[1fr_350px] gap-8">

        {/* Left Column: The Components */}
        <div className="space-y-4">
          <h2 className="text-sm font-semibold text-neutral-400 uppercase tracking-widest mb-6">Identified Layers ({manifest.components.length})</h2>

          <div className="flex flex-col gap-3">
            {manifest.components.map((comp: any) => (
              <div key={comp.layer_id} className={`group flex items-center justify-between p-4 rounded-xl border transition-colors ${getStatusColor(comp.status)} ${manifest.status === 'locked' ? 'opacity-70 pointer-events-none' : 'hover:border-neutral-700 bg-neutral-900/50 border-neutral-800'}`}>

                <div className="flex items-center gap-4">
                  <div className="w-12 h-12 rounded-lg bg-neutral-950 flex items-center justify-center border border-neutral-800 relative z-10 group/thumb overflow-visible">
                    {comp.layer_id.includes("img") ? (
                      comp.export_path ? (
                        <>
                          <img src={`http://localhost:8000/api/${comp.export_path}`} alt={comp.layer_name} className="w-full h-full object-contain p-1" />
                          {/* Hover Preview Box */}
                          <div className="absolute left-14 top-1/2 -translate-y-1/2 z-50 hidden group-hover/thumb:flex items-center justify-center bg-neutral-900 border border-neutral-700 rounded-xl shadow-2xl p-2 w-[240px] h-[240px] pointer-events-none">
                            <img src={`http://localhost:8000/api/${comp.export_path}`} alt={comp.layer_name} className="max-w-full max-h-full object-contain bg-white/5 rounded-lg" />
                          </div>
                        </>
                      ) : (
                        <ImageIcon className="w-5 h-5 text-neutral-600" />
                      )
                    ) : (
                      <span className="font-serif text-xl font-bold text-neutral-600">T</span>
                    )}
                  </div>
                  <div>
                    <h3 className="font-medium text-white">{comp.layer_name}</h3>
                    <p className="text-sm text-neutral-400 truncate max-w-md">{comp.text_content || `Image: ${comp.intrinsic_width}x${comp.intrinsic_height}`}</p>
                  </div>
                </div>

                <div className="flex items-center gap-4">
                  {/* Confidence Badge */}
                  <div className="text-right mr-4">
                    <div className="text-xs uppercase tracking-wider text-neutral-500 font-semibold mb-1">Confidence</div>
                    <div className="text-sm font-mono">{(comp.confidence * 100).toFixed(0)}%</div>
                  </div>

                  {/* Slot Selector */}
                  <select
                    value={comp.assigned_slot}
                    onChange={(e) => updateComponent(comp.layer_id, e.target.value, "auto")}
                    className="bg-neutral-950 border border-neutral-800 text-sm rounded-lg px-4 py-2 focus:ring-2 focus:ring-white outline-none w-48 text-white transition-all hover:bg-neutral-900"
                  >
                    <option value="unknown">Unknown</option>
                    <option value="logo">Logo</option>
                    <option value="hero_image">Hero Image</option>
                    <option value="headline">Headline</option>
                    <option value="sub_headline">Sub Headline</option>
                    <option value="price_block">Price Block</option>
                    <option value="cta">CTA Button</option>
                    <option value="legal">Legal / Reg</option>
                    <option value="bg_color">Background</option>
                    <option value="decorative">Decorative (Ignore)</option>
                  </select>

                  <button
                    onClick={() => updateComponent(comp.layer_id, "decorative", "decorative")}
                    className="p-2 hover:bg-neutral-800 rounded-lg text-neutral-500 hover:text-white transition-colors"
                    title="Mark as decorative bounds"
                  >
                    <EyeOff className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Column: Platform Setup Preview */}
        <div>
          <div className="bg-neutral-900 rounded-2xl border border-neutral-800 p-6 sticky top-8">
            <h2 className="text-sm font-semibold text-neutral-400 uppercase tracking-widest mb-6">Target Run</h2>

            <div className="space-y-4 mb-8">
              <div className="flex items-center justify-between pb-4 border-b border-neutral-800/50">
                <span className="text-neutral-400">Total Variants</span>
                <span className="font-medium">84 formats</span>
              </div>
              <div className="flex items-center justify-between pb-4 border-b border-neutral-800/50">
                <span className="text-neutral-400">Platforms</span>
                <span className="font-medium">6 networks</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-neutral-400">Engine Profile</span>
                <span className="font-mono text-sm px-2 py-1 bg-neutral-800 rounded">Standard V2</span>
              </div>
            </div>

            <div className="bg-amber-500/10 border border-amber-500/20 rounded-xl p-4 text-sm text-amber-500/90 leading-relaxed">
              <AlertTriangle className="w-4 h-4 mb-2 inline-block mr-2" />
              Before locking, ensure all unclassified layers are allocated to a valid slot or marked as decorative.
            </div>
          </div>
        </div>

      </div>
    </main>
  );
}
