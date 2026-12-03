"""Renderers for the page spec (ADR 0017, slice 2b: HTML)."""

from app.services.design_render.html import RenderError, render_html, runtime_hash

__all__ = ["RenderError", "render_html", "runtime_hash"]
