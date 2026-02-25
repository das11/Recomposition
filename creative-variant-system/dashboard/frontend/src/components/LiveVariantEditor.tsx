"use client";

import { useEffect, useState } from "react";
import { Rnd } from "react-rnd";
import { Save, AlertCircle } from "lucide-react";

export default function LiveVariantEditor({ creativeId, variantId }: { creativeId: string, variantId: string }) {
    const [data, setData] = useState<any>(null);
    const [overrides, setOverrides] = useState<any>({});
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch(`http://localhost:8000/api/variants/${creativeId}/${variantId}/context`)
            .then(res => {
                if (!res.ok) throw new Error("HTTP Status " + res.status);
                return res.json();
            })
            .then(json => {
                setData(json.context);
                setOverrides(json.overrides || {});
                setLoading(false);
            })
            .catch(err => {
                console.error("Fetch failed:", err);
                setData({ error: true, message: "Network Request Blocked (Check your Adblocker for URLs containing 'ad' or '160x600')" });
                setLoading(false);
            });
    }, [creativeId, variantId]);

    const handleDragStop = (slot: string, d: { x: number, y: number }) => {
        setOverrides((prev: any) => ({
            ...prev,
            [slot]: { ...prev[slot], x: Math.round(d.x), y: Math.round(d.y) }
        }));
    };

    const getLayout = (slot: string) => {
        const defaultLayout = data.layout && data.layout[slot] ? data.layout[slot] : { x: 0, y: 0, w: 100, h: 50 };
        const override = overrides[slot] || {};

        return {
            x: override.x !== undefined ? override.x : defaultLayout.x,
            y: override.y !== undefined ? override.y : defaultLayout.y,
            width: override.width !== undefined ? override.width : defaultLayout.w,
            height: override.height !== undefined ? override.height : defaultLayout.h
        };
    };

    const handleResizeStop = (slot: string, ref: any, position: any) => {
        setOverrides((prev: any) => ({
            ...prev,
            [slot]: {
                ...prev[slot],
                width: ref.style.width,
                height: ref.style.height,
                x: position.x,
                y: position.y
            }
        }));
    };

    const handleDeleteLayer = (slot: string) => {
        setOverrides((prev: any) => ({
            ...prev,
            [slot]: {
                ...prev[slot],
                hidden: true
            }
        }));
    };

    const handleFontSizeChange = (slot: string, defaultSize: number, change: number) => {
        setOverrides((prev: any) => {
            const currentSize = prev[slot]?.fontSize || defaultSize;
            return {
                ...prev,
                [slot]: {
                    ...prev[slot],
                    fontSize: Math.max(8, currentSize + change)
                }
            };
        });
    };

    const getFontSize = (slot: string, defaultSize: number) => {
        return overrides[slot]?.fontSize || defaultSize;
    };

    const saveOverrides = async () => {
        await fetch(`http://localhost:8000/api/variants/${creativeId}/${variantId}/overrides`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ overrides })
        });
        alert("Layout Overrides Saved! This variant will render perfectly next time.");
    };

    if (loading) return <div>Loading Engine Preview...</div>;
    if (data?.error) return (
        <div className="flex flex-col items-center justify-center p-8 bg-neutral-900 rounded-xl border border-red-500/50 shadow-2xl relative">
            <AlertCircle className="w-12 h-12 text-red-500 mb-4" />
            <h2 className="text-xl font-bold text-white mb-2">Editor Blocked</h2>
            <p className="text-neutral-400 text-center max-w-md">
                Your browser extension (likely an Adblocker or Privacy tool) is blocking the layout editor from loading because the component URL contains ad-related keywords like <code>google_display</code> or <code>160x600</code>.
            </p>
            <p className="text-white mt-4 bg-red-500/10 px-4 py-2 rounded font-mono text-sm border border-red-500/20">
                Please whitelist localhost:3000 in your extension.
            </p>
        </div>
    );
    if (!data) return null;

    // We recreate the Jinja template layout engine natively in React so it supports RND
    return (
        <div className="bg-neutral-900 border border-neutral-800 rounded-2xl overflow-hidden p-8 flex flex-col items-center justify-center min-h-[500px]">

            <div className="flex w-full justify-between items-center mb-6 max-w-2xl">
                <div className="text-white font-medium">{variantId}</div>
                <button
                    onClick={saveOverrides}
                    className="flex items-center gap-2 bg-indigo-500 hover:bg-indigo-600 text-white px-4 py-2 rounded-lg font-medium transition-colors"
                >
                    <Save className="w-4 h-4" /> Save Layout Patch
                </button>
            </div>

            {/* The Ad Canvas */}
            <div
                style={{
                    width: data.canvas_width,
                    height: data.canvas_height,
                    backgroundColor: "#ffffff",
                    backgroundImage: data.bg_color_path ? `url('http://localhost:8000${data.bg_color_path}')` : 'none',
                    backgroundSize: 'cover',
                    backgroundPosition: 'center',
                    overflow: "hidden",
                    position: "relative",
                    boxShadow: "0 20px 40px rgba(0,0,0,0.5)"
                }}
            >
                {/* Hero Panel */}
                {data.hero_image_path && !overrides?.hero_image?.hidden && (
                    <Rnd
                        position={{ x: getLayout("hero_image").x, y: getLayout("hero_image").y }}
                        size={{ width: getLayout("hero_image").width, height: getLayout("hero_image").height }}
                        onDragStop={(e, d) => handleDragStop("hero_image", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("hero_image", ref, position)}
                        className="group hover:ring-2 hover:ring-indigo-500 transition-all cursor-move z-10"
                        style={{
                            backgroundColor: "transparent",
                            backgroundImage: `url('http://localhost:8000${data.hero_image_path}')`,
                            backgroundSize: data.hero_bg_size || 'cover',
                            backgroundPosition: data.hero_anchor || 'center',
                            backgroundRepeat: 'no-repeat'
                        }}
                    >
                        <div className="absolute inset-0 hidden group-hover:flex items-center justify-center bg-indigo-500/20 text-indigo-700 font-bold text-xs backdrop-blur-sm">Hero Image</div>
                        <button onClick={() => handleDeleteLayer("hero_image")} className="absolute -top-2 -right-2 bg-red-500 text-white w-5 h-5 rounded-full hidden group-hover:flex items-center justify-center text-xs font-bold shadow-md z-50 hover:bg-red-600 transition-colors">✕</button>
                    </Rnd>
                )}

                {/* Logo */}
                {data.logo_path && !overrides?.logo?.hidden && (
                    <Rnd
                        position={{ x: getLayout("logo").x, y: getLayout("logo").y }}
                        size={{ width: getLayout("logo").width, height: getLayout("logo").height }}
                        onDragStop={(e, d) => handleDragStop("logo", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("logo", ref, position)}
                        className="group hover:ring-2 hover:ring-blue-500 cursor-move relative z-20"
                        enableResizing={true}
                    >
                        <img src={`http://localhost:8000${data.logo_path}`} style={{ width: "100%", height: "100%", objectFit: "contain", objectPosition: "right top" }} draggable={false} />
                        <button onClick={() => handleDeleteLayer("logo")} className="absolute -top-2 -right-2 bg-red-500 text-white w-5 h-5 rounded-full hidden group-hover:flex items-center justify-center text-xs font-bold shadow-md z-50 hover:bg-red-600 transition-colors">✕</button>
                    </Rnd>
                )}

                {/* Legal */}
                {data.legal_visible && data.legal_path && !overrides?.legal?.hidden && (
                    <Rnd
                        position={{ x: getLayout("legal").x, y: getLayout("legal").y }}
                        size={{ width: getLayout("legal").width, height: getLayout("legal").height }}
                        onDragStop={(e, d) => handleDragStop("legal", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("legal", ref, position)}
                        className="group hover:ring-2 hover:ring-rose-500 cursor-move relative z-20"
                        enableResizing={true}
                    >
                        <img src={`http://localhost:8000${data.legal_path}`} style={{ width: "100%", height: "100%", objectFit: "contain", objectPosition: "right top" }} draggable={false} />
                        <button onClick={() => handleDeleteLayer("legal")} className="absolute -top-2 -right-2 bg-red-500 text-white w-5 h-5 rounded-full hidden group-hover:flex items-center justify-center text-xs font-bold shadow-md z-50 hover:bg-red-600 transition-colors">✕</button>
                    </Rnd>
                )}

                {/* Headline */}
                {data.headline_text && !overrides?.headline?.hidden && (
                    <Rnd
                        position={{ x: getLayout("headline").x, y: getLayout("headline").y }}
                        size={{ width: getLayout("headline").width, height: getLayout("headline").height === "auto" ? "auto" : getLayout("headline").height }}
                        onDragStop={(e, d) => handleDragStop("headline", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("headline", ref, position)}
                        className="group hover:ring-2 hover:ring-amber-500 cursor-move relative z-20 bg-white/0"
                        enableResizing={true}
                    >
                        <div className="headline w-full h-full" style={{ fontFamily: 'Georgia, serif', fontSize: getFontSize("headline", data.canvas_height > 300 ? 24 : 18), fontWeight: 'bold', color: data.headline_color || '#1a1a1a', lineHeight: 1.2, display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{data.headline_text}</div>
                        <div className="absolute -top-8 -right-2 flex gap-1 hidden group-hover:flex z-50">
                            <button onClick={() => handleFontSizeChange("headline", data.canvas_height > 300 ? 24 : 18, 2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A+</button>
                            <button onClick={() => handleFontSizeChange("headline", data.canvas_height > 300 ? 24 : 18, -2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A-</button>
                            <button onClick={() => handleDeleteLayer("headline")} className="bg-red-500 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shadow-md hover:bg-red-600 transition-colors">✕</button>
                        </div>
                    </Rnd>
                )}

                {/* Sub Headline */}
                {data.sub_headline_visible && data.sub_headline_text && !overrides?.sub_headline?.hidden && (
                    <Rnd
                        position={{ x: getLayout("sub_headline").x, y: getLayout("sub_headline").y }}
                        size={{ width: getLayout("sub_headline").width, height: getLayout("sub_headline").height === "auto" ? "auto" : getLayout("sub_headline").height }}
                        onDragStop={(e, d) => handleDragStop("sub_headline", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("sub_headline", ref, position)}
                        className="group hover:ring-2 hover:ring-purple-500 cursor-move relative z-20 bg-white/0"
                        enableResizing={true}
                    >
                        <div className="sub-headline w-full h-full" style={{ fontFamily: 'Arial, sans-serif', fontSize: getFontSize("sub_headline", 14), color: data.sub_headline_color || '#444' }}>{data.sub_headline_text}</div>
                        <div className="absolute -top-8 -right-2 flex gap-1 hidden group-hover:flex z-50">
                            <button onClick={() => handleFontSizeChange("sub_headline", 14, 2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A+</button>
                            <button onClick={() => handleFontSizeChange("sub_headline", 14, -2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A-</button>
                            <button onClick={() => handleDeleteLayer("sub_headline")} className="bg-red-500 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shadow-md hover:bg-red-600 transition-colors">✕</button>
                        </div>
                    </Rnd>
                )}

                {/* Price */}
                {data.price_visible && data.price_text && !overrides?.price?.hidden && (
                    <Rnd
                        position={{ x: getLayout("price").x, y: getLayout("price").y }}
                        size={{ width: getLayout("price").width, height: getLayout("price").height === "auto" ? "auto" : getLayout("price").height }}
                        onDragStop={(e, d) => handleDragStop("price", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("price", ref, position)}
                        className="group hover:ring-2 hover:ring-red-500 cursor-move relative z-20 bg-white/0"
                        enableResizing={true}
                    >
                        <div className="price-block w-full h-full" style={{ fontFamily: 'Arial, sans-serif', fontSize: getFontSize("price", 16), fontWeight: 'bold', color: data.price_color || '#1a1a1a', lineHeight: 1.4 }}>{data.price_text}</div>
                        <div className="absolute -top-8 -right-2 flex gap-1 hidden group-hover:flex z-50">
                            <button onClick={() => handleFontSizeChange("price", 16, 2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A+</button>
                            <button onClick={() => handleFontSizeChange("price", 16, -2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A-</button>
                            <button onClick={() => handleDeleteLayer("price")} className="bg-red-500 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shadow-md hover:bg-red-600 transition-colors">✕</button>
                        </div>
                    </Rnd>
                )}

                {/* CTA */}
                {data.cta_text && !overrides?.cta?.hidden && (
                    <Rnd
                        position={{ x: getLayout("cta").x, y: getLayout("cta").y }}
                        size={{ width: getLayout("cta").width, height: getLayout("cta").height === "auto" ? "auto" : getLayout("cta").height }}
                        onDragStop={(e, d) => handleDragStop("cta", d)}
                        onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("cta", ref, position)}
                        className="group hover:ring-2 hover:ring-emerald-500 cursor-move relative z-20 min-h-[30px]"
                        enableResizing={true}
                    >
                        <div className="cta w-full h-full" style={{ fontFamily: 'Arial, sans-serif', fontSize: getFontSize("cta", 14), fontWeight: 'bold', color: '#ffffff', backgroundColor: '#000000', padding: '8px 16px', display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 4 }}>{data.cta_text}</div>
                        <div className="absolute -top-8 -right-2 flex gap-1 hidden group-hover:flex z-50">
                            <button onClick={() => handleFontSizeChange("cta", 14, 2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A+</button>
                            <button onClick={() => handleFontSizeChange("cta", 14, -2)} className="bg-neutral-800 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold hover:bg-neutral-700 shadow-md">A-</button>
                            <button onClick={() => handleDeleteLayer("cta")} className="bg-red-500 text-white w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shadow-md hover:bg-red-600 transition-colors">✕</button>
                        </div>
                    </Rnd>
                )}
            </div>

            <div className="mt-8 text-neutral-500 text-sm flex items-center gap-2 max-w-2xl text-center">
                <AlertCircle className="w-4 h-4" />
                Drag components to adjust their positioning. Clicking Save will inject an override payload into the backend Composer CSS logic.
            </div>
        </div>
    );
}
