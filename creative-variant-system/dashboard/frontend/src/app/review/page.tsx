"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, XCircle, MessageSquare, ExternalLink, Image as ImageIcon } from "lucide-react";

export default function ReviewDashboard() {
    const [variants, setVariants] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [activeEditorVariant, setActiveEditorVariant] = useState<string | null>(null);
    const creativeId = "testfile_2"; // Hardcoded for this demo phase

    useEffect(() => {
        fetchVariants();
    }, []);

    const fetchVariants = async () => {
        try {
            const res = await fetch(`http://localhost:8000/api/variants/${creativeId}`);
            if (!res.ok) throw new Error("Failed to fetch variants");
            const data = await res.json();
            setVariants(data.variants);
        } catch (err: any) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    };

    const submitFeedback = async (variantId: string, status: string, comment: string) => {
        try {
            const res = await fetch(`http://localhost:8000/api/variants/${creativeId}/${variantId}/feedback`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ status, comment }),
            });
            if (res.ok) {
                // Update the variant in state directly to avoid refetching all
                setVariants(prev => prev.map(v => v.id === variantId ? { ...v, status, comment } : v));
            }
        } catch (err) {
            console.error(err);
        }
    };

    if (loading) return <div className="p-8 text-neutral-400">Loading Rendered Variants...</div>;
    if (error) return <div className="p-8 text-red-400">Error: {error}. Is the backend running?</div>;

    const approvedCount = variants.filter(v => v.status === "approved").length;
    const rejectedCount = variants.filter(v => v.status === "rejected").length;
    const pendingCount = variants.length - approvedCount - rejectedCount;

    if (activeEditorVariant) {
        return (
            <main className="min-h-screen bg-neutral-950 text-neutral-100 p-8 font-sans">
                <div className="mb-6">
                    <button onClick={() => {
                        setActiveEditorVariant(null);
                        fetchVariants(); // Refetch to show the newly generated PNG
                    }} className="text-sm text-neutral-400 hover:text-white transition-colors flex items-center gap-2 w-fit">
                        ← Back to Review Grid
                    </button>
                </div>
                <LiveVariantEditor creativeId={creativeId} variantId={activeEditorVariant} />
            </main>
        );
    }

    return (
        <main className="min-h-screen bg-neutral-950 text-neutral-100 p-8 font-sans">
            {/* Header */}
            <header className="flex items-center justify-between mb-8 pb-8 border-b border-neutral-800">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Variant Review & QA</h1>
                    <div className="flex items-center gap-4 mt-2 text-sm text-neutral-400">
                        <span className="font-mono text-xs">{creativeId}</span>
                        <span>•</span>
                        <span>{variants.length} Rendered Assets</span>
                    </div>
                </div>

                <div className="flex gap-4">
                    <div className="px-4 py-2 bg-neutral-900 border border-neutral-800 rounded-lg flex flex-col items-center">
                        <span className="text-xs text-neutral-500 uppercase tracking-widest font-semibold">Pending</span>
                        <span className="text-lg font-mono text-white">{pendingCount}</span>
                    </div>
                    <div className="px-4 py-2 bg-emerald-500/10 border border-emerald-500/20 text-emerald-500 rounded-lg flex flex-col items-center">
                        <span className="text-xs uppercase tracking-widest font-semibold">Approved</span>
                        <span className="text-lg font-mono">{approvedCount}</span>
                    </div>
                    <div className="px-4 py-2 bg-rose-500/10 border border-rose-500/20 text-rose-500 rounded-lg flex flex-col items-center">
                        <span className="text-xs uppercase tracking-widest font-semibold">Rejected</span>
                        <span className="text-lg font-mono">{rejectedCount}</span>
                    </div>
                </div>
            </header>

            <div className="mb-6">
                <a href="/" className="text-sm text-neutral-400 hover:text-white transition-colors flex items-center gap-2 w-fit">
                    ← Back to Control Room
                </a>
            </div>

            {/* Grid Layout */}
            {variants.length === 0 ? (
                <div className="flex flex-col items-center justify-center p-24 text-neutral-500 border border-dashed border-neutral-800 rounded-2xl">
                    <ImageIcon className="w-12 h-12 mb-4 opacity-50" />
                    <p>No variants found. Did you run the render and export pipeline?</p>
                </div>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                    {variants.map((v) => (
                        <VariantCard key={v.id} variant={v} onSubmit={submitFeedback} onLaunchEditor={(id) => setActiveEditorVariant(id)} />
                    ))}
                </div>
            )}
        </main>
    );
}

import LiveVariantEditor from "@/components/LiveVariantEditor";
//... skipped imports, assuming ExternalLink is available above

function VariantCard({ variant, onSubmit, onLaunchEditor }: { variant: any, onSubmit: (id: string, s: string, c: string) => void, onLaunchEditor: (v: string) => void }) {
    const [comment, setComment] = useState(variant.comment || "");
    const [showQA, setShowQA] = useState(false);

    const statusColors: any = {
        pending: "bg-neutral-800 text-neutral-400 border-neutral-700",
        approved: "bg-emerald-500/10 text-emerald-500 border-emerald-500/30",
        rejected: "bg-rose-500/10 text-rose-500 border-rose-500/30",
    };

    const currentImageUrl = showQA && variant.qa_url ? variant.qa_url : variant.url;

    return (
        <div className={`flex flex-col rounded-2xl border bg-neutral-900 overflow-hidden transition-colors ${statusColors[variant.status]}`}>

            {/* Target Asset Render */}
            <div className="bg-neutral-950 p-4 flex items-center justify-center h-48 border-b border-neutral-800/50 relative group">
                <a href={`http://localhost:8000${currentImageUrl}?t=${Date.now()}`} target="_blank" rel="noreferrer" className="absolute inset-0 z-10 hidden group-hover:flex items-center justify-center bg-black/50 backdrop-blur-sm transition-all">
                    <ExternalLink className="w-6 h-6 text-white" />
                </a>
                <img
                    src={`http://localhost:8000${currentImageUrl}?t=${Date.now()}`}
                    alt={variant.id}
                    className="max-w-full max-h-full object-contain pointer-events-none drop-shadow-lg"
                />
            </div>

            <div className="p-4 flex flex-col flex-1 gap-4">
                {/* Title */}
                <div className="flex items-start justify-between">
                    <div>
                        <div className="text-xs text-neutral-500 mb-1">{variant.filename.split('.').pop()?.toUpperCase()}</div>
                        <div className="text-sm font-medium text-white truncate max-w-[120px]" title={variant.id}>{variant.id}</div>
                    </div>
                    <div className="flex flex-col gap-1 items-end">
                        <button
                            onClick={() => onLaunchEditor(variant.id)}
                            className="text-[10px] uppercase tracking-wider font-bold px-2 py-1 rounded transition-colors bg-indigo-500/20 text-indigo-400 hover:bg-indigo-500 hover:text-white border border-indigo-500/20"
                        >
                            Live Editor
                        </button>
                        {variant.qa_url && (
                            <button
                                onClick={() => setShowQA(!showQA)}
                                className={`text-[10px] uppercase tracking-wider font-bold px-2 py-1 rounded transition-colors ${showQA ? 'bg-indigo-500 text-white' : 'bg-neutral-800 text-neutral-400 hover:text-white'}`}
                            >
                                {showQA ? 'Hide QA' : 'QA Mode'}
                            </button>
                        )}
                    </div>
                </div>

                {/* Feedback Input */}
                <div className="mt-auto space-y-3">
                    <div className="relative">
                        <MessageSquare className="absolute left-3 top-2.5 w-4 h-4 text-neutral-500" />
                        <input
                            type="text"
                            placeholder="Add design feedback..."
                            value={comment}
                            onChange={(e) => setComment(e.target.value)}
                            className="w-full bg-neutral-950 border border-neutral-800 rounded-lg pl-9 pr-3 py-2 text-sm text-white placeholder-neutral-600 focus:outline-none focus:ring-1 focus:ring-neutral-500 transition-all"
                        />
                    </div>

                    {/* Action Buttons */}
                    <div className="grid grid-cols-2 gap-2">
                        <button
                            onClick={() => onSubmit(variant.id, "rejected", comment)}
                            className={`flex items-center justify-center gap-2 py-2 rounded-lg text-sm font-medium transition-all ${variant.status === "rejected"
                                ? "bg-rose-500 text-white"
                                : "bg-neutral-950 text-neutral-400 hover:bg-neutral-800 hover:text-rose-400"
                                }`}
                        >
                            <XCircle className="w-4 h-4" /> Reject
                        </button>
                        <button
                            onClick={() => onSubmit(variant.id, "approved", comment)}
                            className={`flex items-center justify-center gap-2 py-2 rounded-lg text-sm font-medium transition-all ${variant.status === "approved"
                                ? "bg-emerald-500 text-white"
                                : "bg-neutral-950 text-neutral-400 hover:bg-neutral-800 hover:text-emerald-400"
                                }`}
                        >
                            <CheckCircle2 className="w-4 h-4" /> Approve
                        </button>
                    </div>
                </div>

            </div>
        </div>
    );
}
