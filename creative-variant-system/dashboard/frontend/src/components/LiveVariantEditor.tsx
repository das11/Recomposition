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
            .then(res => res.json())
            .then(json => {
                setData(json.context);
                setOverrides(json.overrides || {});
                setLoading(false);
            });
    }, [creativeId, variantId]);

    const handleDragStop = (slot: string, d: { x: number, y: number }) => {
        setOverrides((prev: any) => ({
            ...prev,
            [slot]: { ...prev[slot], x: (prev[slot]?.x || 0) + d.x, y: (prev[slot]?.y || 0) + d.y }
        }));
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

    const saveOverrides = async () => {
        await fetch(`http://localhost:8000/api/variants/${creativeId}/${variantId}/overrides`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ overrides })
        });
        alert("Layout Overrides Saved! This variant will render perfectly next time.");
    };

    if (loading) return <div>Loading Engine Preview...</div>;
    if (!data) return null;

    // We recreate the Jinja template layout engine natively in React so it supports RND
    return (
        <div className="bg-neutral-900 border border-neutral-800 rounded-2xl overflow-hidden p-8 flex flex-col items-center justify-center min-h-[500px]">

            <div className="flex w-full justify-between items-center mb-6 max-w-2xl">
                <div className="text-white font-medium">{variantId}</div>
                <button onClick={saveOverrides} className="flex items-center gap-2 bg-indigo-500 hover:bg-indigo-600 text-white px-4 py-2 rounded-lg font-medium transition-colors">
                    <Save className="w-4 h-4" /> Save Layout Patch
                </button>
            </div>

            {/* The Ad Canvas */}
            <div
                style={{
                    width: data.canvas_width,
                    height: data.canvas_height,
                    display: "flex",
                    flexDirection: data.flex_direction as any,
                    backgroundColor: "#ffffff",
                    backgroundImage: data.bg_color_path ? `url('http://localhost:8000${data.bg_color_path}')` : 'none',
                    backgroundSize: 'cover',
                    backgroundPosition: 'center',
                    overflow: "hidden",
                    position: "relative",
                    boxShadow: "0 20px 40px rgba(0,0,0,0.5)"
                }}
                className=""
            >
                {/* Hero Panel */}
                <div
                    style={{
                        position: "relative",
                        width: `${data.hero_panel_width_pct}%`,
                        height: `${data.hero_panel_height_pct}%`,
                        backgroundColor: "transparent",
                        backgroundImage: data.hero_image_path ? `url('http://localhost:8000${data.hero_image_path}')` : 'none',
                        backgroundSize: data.hero_bg_size || 'cover',
                        backgroundPosition: data.hero_anchor || 'center',
                        backgroundRepeat: 'no-repeat',
                        overflow: 'hidden'
                    }}
                >
                    {data.hero_image_path && (
                        <Rnd
                            default={{ x: 0, y: 0, width: "100%", height: "100%" }}
                            position={overrides["hero_image"] ? { x: overrides["hero_image"].x || 0, y: overrides["hero_image"].y || 0 } : undefined}
                            size={overrides["hero_image"] ? { width: overrides["hero_image"].width || "100%", height: overrides["hero_image"].height || "100%" } : undefined}
                            onDragStop={(e, d) => handleDragStop("hero_image", d)}
                            onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("hero_image", ref, position)}
                            className="group hover:ring-2 hover:ring-indigo-500 transition-all cursor-move z-10"
                        >
                            <div className="absolute inset-0 hidden group-hover:flex items-center justify-center bg-indigo-500/20 text-indigo-700 font-bold text-xs backdrop-blur-sm">Hero Image</div>
                        </Rnd>
                    )}
                </div>

                {/* Info Panel */}
                <div
                    style={{
                        width: `${data.info_panel_width_pct}%`,
                        height: `${data.info_panel_height_pct}%`,
                        display: "flex",
                        flexDirection: "column",
                        padding: 0,
                        overflow: "hidden",
                        position: "relative",
                        backgroundColor: "transparent"
                    }}
                >
                    <div className="logo-row" style={{ display: 'flex', justifyContent: 'flex-end', padding: '16px 16px 0 16px' }}>
                        {data.logo_path && (
                            <Rnd
                                default={{ x: 0, y: 0, width: "auto", height: "auto" }}
                                position={overrides["logo"] ? { x: overrides["logo"].x || 0, y: overrides["logo"].y || 0 } : undefined}
                                size={overrides["logo"] ? { width: overrides["logo"].width || "auto", height: overrides["logo"].height || "auto" } : undefined}
                                onDragStop={(e, d) => handleDragStop("logo", d)}
                                onResizeStop={(e, direction, ref, delta, position) => handleResizeStop("logo", ref, position)}
                                className="group hover:ring-2 hover:ring-blue-500 cursor-move relative inline-block z-20"
                                enableResizing={true}
                            >
                                <img src={`http://localhost:8000${data.logo_path}`} style={{ maxWidth: 120, height: "auto", objectFit: "contain" }} draggable={false} />
                            </Rnd>
                        )}
                    </div>

                    {data.legal_visible && data.legal_path && (
                        <div className="legal-row" style={{ display: 'flex', justifyContent: 'flex-end', padding: '4px 16px 0 16px' }}>
                            <Rnd
                                default={{ x: 0, y: 0, width: "auto", height: "auto" }}
                                position={overrides["legal"] ? { x: overrides["legal"].x || 0, y: overrides["legal"].y || 0 } : undefined}
                                onDragStop={(e, d) => handleDragStop("legal", d)}
                                className="group hover:ring-2 hover:ring-rose-500 cursor-move relative z-20"
                            >
                                <img src={`http://localhost:8000${data.legal_path}`} style={{ maxWidth: 80, height: "auto", objectFit: "contain" }} draggable={false} />
                            </Rnd>
                        </div>
                    )}

                    <div className="content-area" style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', padding: '16px 20px', gap: '8px' }}>
                        {data.headline_text && (
                            <Rnd
                                default={{ x: 0, y: 0, width: "100%", height: "auto" }}
                                position={overrides["headline"] ? { x: overrides["headline"].x || 0, y: overrides["headline"].y || 0 } : undefined}
                                onDragStop={(e, d) => handleDragStop("headline", d)}
                                className="group hover:ring-2 hover:ring-amber-500 cursor-move relative z-20"
                            >
                                <div className="headline" style={{ fontFamily: 'Georgia, serif', fontSize: data.canvas_height > 300 ? 24 : 18, fontWeight: 'bold', color: data.headline_color || '#1a1a1a', lineHeight: 1.2, display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{data.headline_text}</div>
                            </Rnd>
                        )}

                        {data.sub_headline_visible && data.sub_headline_text && (
                            <Rnd
                                default={{ x: 0, y: 0, width: "100%", height: "auto" }}
                                position={overrides["sub_headline"] ? { x: overrides["sub_headline"].x || 0, y: overrides["sub_headline"].y || 0 } : undefined}
                                onDragStop={(e, d) => handleDragStop("sub_headline", d)}
                                className="group hover:ring-2 hover:ring-purple-500 cursor-move relative z-20"
                            >
                                <div className="sub-headline" style={{ fontFamily: 'Arial, sans-serif', fontSize: 14, color: data.sub_headline_color || '#444' }}>{data.sub_headline_text}</div>
                            </Rnd>
                        )}

                        {data.divider_visible && (
                            <div className="divider" style={{ width: 40, height: 1, background: '#888', margin: '4px 0' }}></div>
                        )}

                        {data.price_visible && data.price_text && (
                            <Rnd
                                default={{ x: 0, y: 0, width: "auto", height: "auto" }}
                                position={overrides["price"] ? { x: overrides["price"].x || 0, y: overrides["price"].y || 0 } : undefined}
                                onDragStop={(e, d) => handleDragStop("price", d)}
                                className="group hover:ring-2 hover:ring-red-500 cursor-move relative z-20"
                            >
                                <div className="price-block" style={{ fontFamily: 'Arial, sans-serif', fontSize: 16, fontWeight: 'bold', color: data.price_color || '#1a1a1a', lineHeight: 1.4 }}>{data.price_text}</div>
                            </Rnd>
                        )}

                        {data.divider_visible && (
                            <div className="divider" style={{ width: 40, height: 1, background: '#888', margin: '4px 0' }}></div>
                        )}

                        {data.cta_text && (
                            <Rnd
                                default={{ x: 0, y: 0, width: "auto", height: "auto" }}
                                position={overrides["cta"] ? { x: overrides["cta"].x || 0, y: overrides["cta"].y || 0 } : undefined}
                                onDragStop={(e, d) => handleDragStop("cta", d)}
                                className="group hover:ring-2 hover:ring-emerald-500 cursor-move relative z-20"
                            >
                                <div className="cta" style={{ fontFamily: 'Arial, sans-serif', fontSize: 14, fontWeight: 'bold', color: '#ffffff', backgroundColor: '#000000', padding: '8px 16px', display: 'inline-block', alignSelf: 'flex-start', marginTop: 8, borderRadius: 4 }}>{data.cta_text}</div>
                            </Rnd>
                        )}
                    </div>
                </div>

            </div>

            <div className="mt-8 text-neutral-500 text-sm flex items-center gap-2 max-w-2xl text-center">
                <AlertCircle className="w-4 h-4" />
                Drag components to adjust their positioning. Clicking Save will inject an override payload into the backend Composer CSS logic.
            </div>
        </div>
    );
}
