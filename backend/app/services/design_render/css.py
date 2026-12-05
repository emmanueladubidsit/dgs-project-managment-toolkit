"""The fixed stylesheet (ADR 0017, slice 2b). It contains no literal colour: every colour is a
``var(--c-...)`` defined in the token block, which a test enforces. Generated rules loop over the
fixed vocabularies in the component registry."""

from app.services.design_document import registry as R

_STATIC = """
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;--d:1}
html[data-density="compact"]{--d:.7}
body{margin:0;background:var(--c-background);color:var(--c-text);font-family:var(--font-body);font-size:var(--fs-body);line-height:var(--lh-body);font-weight:var(--fw-body);letter-spacing:var(--ls-body);overflow-wrap:anywhere}
[hidden]{display:none!important}
img,svg{max-width:100%}
a{color:var(--c-primary)}
h1,h2,h3,h4,h5,h6{font-family:var(--font-heading);margin:0;color:inherit}
h1{font-size:var(--fs-h1);line-height:var(--lh-h1);font-weight:var(--fw-h1);letter-spacing:var(--ls-h1)}
h2{font-size:var(--fs-h2);line-height:var(--lh-h2);font-weight:var(--fw-h2);letter-spacing:var(--ls-h2)}
h3{font-size:var(--fs-h3);line-height:var(--lh-h3);font-weight:var(--fw-h3);letter-spacing:var(--ls-h3)}
h4{font-size:var(--fs-h4);line-height:var(--lh-h4);font-weight:var(--fw-h4);letter-spacing:var(--ls-h4)}
h5{font-size:var(--fs-h5);line-height:var(--lh-h5);font-weight:var(--fw-h5);letter-spacing:var(--ls-h5)}
h6{font-size:var(--fs-h6);line-height:var(--lh-h6);font-weight:var(--fw-h6);letter-spacing:var(--ls-h6)}
p{margin:0}
code,pre{font-family:var(--font-mono)}
:focus-visible{outline:var(--bw-medium) solid var(--c-primary);outline-offset:2px}
.dgs-sr{position:absolute!important;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
.dgs-frame{container-type:inline-size;container-name:dgs;width:100%;min-height:100vh}
html[data-viewport="tablet"] .dgs-frame{max-width:768px;margin-inline:auto;border-inline:var(--bw-thin) solid var(--c-border)}
html[data-viewport="phone"] .dgs-frame{max-width:390px;margin-inline:auto;border-inline:var(--bw-thin) solid var(--c-border)}
.dgs-screen{display:block}
.dgs-screen:focus{outline:none}
.dgs-main{max-width:var(--content-width);margin-inline:auto;width:100%}
.dgs-header{border-bottom:var(--bw-thin) solid var(--c-border)}
.dgs-stack,.dgs-row,.dgs-cols,.dgs-grid,.dgs-section,.dgs-card,.dgs-form{min-width:0}
.dgs-stack,.dgs-section,.dgs-form{display:flex;flex-direction:column;gap:calc(var(--space-md)*var(--d))}
.dgs-row{display:flex;flex-direction:row;flex-wrap:wrap;gap:calc(var(--space-md)*var(--d));align-items:center}
.dgs-row.nowrap{flex-wrap:nowrap}
.dgs-row>*{min-width:0}
.dgs-cols,.dgs-grid{display:grid;gap:calc(var(--space-md)*var(--d))}
.dgs-card{display:flex;flex-direction:column;gap:calc(var(--space-sm)*var(--d));padding:calc(var(--space-md)*var(--d));border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md);background:var(--c-background)}
.dgs-card[data-clickable]{cursor:pointer}
.dgs-card-title,.dgs-section-title{font-size:var(--fs-h4);line-height:var(--lh-h4)}
.dgs-section-title{font-size:var(--fs-h3);line-height:var(--lh-h3)}
.dgs-heading{margin:0}
.dgs-text.st-lead{font-size:var(--fs-h5);line-height:var(--lh-h5)}
.dgs-text.st-small{font-size:var(--fs-small);line-height:var(--lh-small)}
.dgs-text.st-caption{font-size:var(--fs-caption);line-height:var(--lh-caption);color:var(--c-muted-text)}
.dgs-list{margin:0;padding-inline-start:1.4em;display:flex;flex-direction:column;gap:calc(var(--space-xs)*var(--d))}
.dgs-hr{border:0;border-top:var(--bw-thin) solid var(--c-border);width:100%}
.dgs-badge{display:inline-flex;align-items:center;align-self:flex-start;padding:calc(var(--space-xs)*.5*var(--d)) calc(var(--space-sm)*var(--d));border:var(--bw-thin) solid var(--tone);border-radius:var(--radius-full);background:color-mix(in srgb,var(--tone) 14%,var(--c-background));color:var(--c-text);font-size:var(--fs-small);font-weight:var(--fw-medium);line-height:1.3}
.dgs-avatar{display:inline-flex;align-items:center;justify-content:center;flex:none;width:2.5rem;height:2.5rem;border-radius:var(--radius-full);font-weight:var(--fw-semibold);font-size:var(--fs-small);background:var(--c-accent);color:var(--c-on-accent)}
.dgs-avatar.sz-sm{width:2rem;height:2rem;font-size:var(--fs-caption)}
.dgs-avatar.sz-lg{width:3.5rem;height:3.5rem;font-size:var(--fs-h5)}
[data-clickable]{cursor:pointer}
.dgs-alert{display:flex;flex-direction:column;gap:calc(var(--space-xs)*var(--d));padding:calc(var(--space-sm)*var(--d)) calc(var(--space-md)*var(--d));border:var(--bw-thin) solid var(--tone);border-inline-start-width:var(--bw-thick);border-radius:var(--radius-md);background:color-mix(in srgb,var(--tone) 10%,var(--c-background));color:var(--c-text)}
.dgs-alert-title{font-weight:var(--fw-semibold)}
.tone-info{--tone:var(--c-info)}.tone-success{--tone:var(--c-success)}.tone-warning{--tone:var(--c-warning)}.tone-danger{--tone:var(--c-danger)}.tone-primary{--tone:var(--c-primary)}.tone-neutral{--tone:var(--c-secondary)}
.dgs-figure{margin:0;display:flex;flex-direction:column;gap:calc(var(--space-xs)*var(--d))}
.dgs-img{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center;width:100%;text-align:center;font-size:var(--fs-small)}
.dgs-img:not(.has-pic),html[data-wireframe="true"] .dgs-img.has-pic{background:var(--c-surface);border:var(--bw-thin) dashed var(--c-border);color:var(--c-muted-text);padding:var(--space-sm);background-image:linear-gradient(to top right,transparent calc(50% - 1px),var(--c-border) 50%,transparent calc(50% + 1px)),linear-gradient(to top left,transparent calc(50% - 1px),var(--c-border) 50%,transparent calc(50% + 1px))}
.dgs-img-label{background:var(--c-surface);padding:0 var(--space-xs)}
.dgs-img.has-pic .dgs-img-label{display:none}
html[data-wireframe="true"] .dgs-img.has-pic .dgs-img-label{display:inline}
.dgs-pic{position:absolute;inset:0;width:100%;height:100%;display:block}
.dgs-pic.fit-cover{object-fit:cover}
.dgs-pic.fit-contain{object-fit:contain}
html[data-wireframe="true"] .dgs-pic{display:none}
.dgs-figure figcaption{font-size:var(--fs-caption);color:var(--c-muted-text)}
.dgs-navbar{display:flex;flex-wrap:wrap;align-items:center;gap:calc(var(--space-md)*var(--d));padding:calc(var(--space-sm)*var(--d)) calc(var(--space-md)*var(--d));background:var(--c-surface)}
.dgs-brand{font-family:var(--font-heading);font-weight:var(--fw-bold);font-size:var(--fs-h5);margin-inline-end:auto}
.dgs-nav-list{display:flex;flex-wrap:wrap;gap:calc(var(--space-xs)*var(--d));list-style:none;margin:0;padding:0}
.dgs-nav-list a,.dgs-menu-list a,.dgs-foot-list a{display:block;padding:calc(var(--space-xs)*var(--d)) calc(var(--space-sm)*var(--d));border-radius:var(--radius-sm);color:var(--c-text);text-decoration:none}
.dgs-nav-list a:hover,.dgs-menu-list a:hover,.dgs-foot-list a:hover{background:color-mix(in srgb,var(--c-primary) 10%,var(--c-background))}
a[aria-current="page"]{font-weight:var(--fw-semibold);background:color-mix(in srgb,var(--c-primary) 14%,var(--c-background));color:var(--c-text)}
.dgs-nav-extra{display:flex;align-items:center;gap:calc(var(--space-sm)*var(--d))}
.dgs-nav-toggle,.dgs-menu-toggle{display:none}
.dgs-sidemenu{flex:none;width:15rem;max-width:100%;border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md);background:var(--c-surface);padding:calc(var(--space-sm)*var(--d))}
.dgs-menu-head{display:flex;align-items:center;justify-content:space-between;gap:var(--space-sm);font-weight:var(--fw-semibold);padding:calc(var(--space-xs)*var(--d)) calc(var(--space-sm)*var(--d))}
.dgs-menu-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:2px}
.dgs-tabs{display:flex;flex-direction:column;gap:calc(var(--space-sm)*var(--d))}
.dgs-tablist{display:flex;flex-wrap:wrap;gap:2px;border-bottom:var(--bw-thin) solid var(--c-border)}
.dgs-tab{font:inherit;background:none;border:0;border-bottom:var(--bw-medium) solid transparent;padding:calc(var(--space-sm)*var(--d)) calc(var(--space-md)*var(--d));color:var(--c-muted-text);cursor:pointer;margin-bottom:calc(var(--bw-thin)*-1)}
.dgs-tab[aria-selected="true"]{color:var(--c-text);border-bottom-color:var(--c-primary);font-weight:var(--fw-semibold)}
.dgs-tabpanel{min-width:0}
.dgs-crumbs ol,.dgs-pagination ol,.dgs-foot-list{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:var(--space-xs);align-items:center}
.dgs-crumbs li+li::before{content:"/";margin-inline-end:var(--space-xs);color:var(--c-muted-text)}
.dgs-crumbs a{color:var(--c-primary)}
.dgs-pagination{display:flex;flex-wrap:wrap;gap:var(--space-xs);align-items:center}
.dgs-pagination button{font:inherit;min-width:2.25rem;min-height:2.25rem;border:var(--bw-thin) solid var(--c-border);background:var(--c-background);color:var(--c-text);border-radius:var(--radius-sm);cursor:pointer}
.dgs-pagination button[aria-current="page"]{background:var(--c-primary);color:var(--c-on-primary);border-color:var(--c-primary)}
.dgs-ellipsis{padding:0 var(--space-xs);color:var(--c-muted-text)}
.dgs-footer{display:flex;flex-wrap:wrap;gap:var(--space-md);justify-content:space-between;align-items:center;padding:calc(var(--space-md)*var(--d));border-top:var(--bw-thin) solid var(--c-border);background:var(--c-surface);color:var(--c-muted-text);font-size:var(--fs-small)}
.dgs-btn{display:inline-flex;align-items:center;justify-content:center;gap:var(--space-xs);min-height:var(--btn-h);padding:calc(var(--btn-py)*var(--d)) var(--btn-px);border:var(--bw-thin) solid transparent;border-radius:var(--btn-radius);font:inherit;font-weight:var(--fw-semibold);line-height:1.2;cursor:pointer;text-align:center;background:var(--c-primary);color:var(--c-on-primary)}
.dgs-btn.sz-sm{min-height:calc(var(--btn-h)*.8);font-size:var(--fs-small)}
.dgs-btn.sz-lg{min-height:calc(var(--btn-h)*1.2);font-size:var(--fs-h6)}
.dgs-btn.v-secondary{background:var(--c-surface);color:var(--c-text);border-color:var(--c-border)}
.dgs-btn.v-ghost{background:transparent;color:var(--c-primary)}
.dgs-btn.v-danger{background:var(--c-danger);color:var(--c-on-danger)}
.dgs-btn:hover:not(:disabled){filter:brightness(.93)}
.dgs-btn:disabled,.dgs-btn[aria-disabled="true"]{opacity:.5;cursor:not-allowed}
.dgs-btn.full{width:100%}
.dgs-icon-btn{font:inherit;font-size:1.4rem;line-height:1;background:none;border:0;color:inherit;cursor:pointer;padding:var(--space-xs);border-radius:var(--radius-sm)}
.dgs-field{display:flex;flex-direction:column;gap:calc(var(--space-xs)*var(--d));min-width:0;border:0;padding:0;margin:0}
.dgs-field>label,.dgs-field>legend{font-weight:var(--fw-medium);padding:0}
.dgs-req{color:var(--c-danger)}
.dgs-control{width:100%;min-height:var(--input-h);padding:calc(var(--space-xs)*var(--d)) var(--space-sm);border:var(--input-bw) solid var(--input-border);border-radius:var(--input-radius);background:var(--c-background);color:var(--c-text);font:inherit}
textarea.dgs-control{resize:vertical}
.dgs-control[aria-invalid="true"]{border-color:var(--c-danger)}
.dgs-hint{font-size:var(--fs-small);color:var(--c-muted-text)}
.dgs-error{font-size:var(--fs-small);color:var(--c-danger)}
.dgs-error:empty{display:none}
.dgs-check-row{display:flex;align-items:center;gap:var(--space-sm)}
.dgs-check-row input[type=checkbox],.dgs-check-row input[type=radio]{width:1.15rem;height:1.15rem;accent-color:var(--c-primary);flex:none}
.dgs-switch-row input{appearance:none;-webkit-appearance:none;flex:none;width:2.6rem;height:1.5rem;border-radius:9999px;background:var(--c-border);position:relative;cursor:pointer;margin:0}
.dgs-switch-row input::after{content:"";position:absolute;top:.2rem;left:.2rem;width:1.1rem;height:1.1rem;border-radius:50%;background:var(--c-background);transition:transform .15s}
.dgs-switch-row input:checked{background:var(--c-primary)}
.dgs-switch-row input:checked::after{transform:translateX(1.1rem)}
.dgs-form-result{font-weight:var(--fw-medium)}
.dgs-form-result:empty{display:none}
.dgs-form-result[data-kind="success"]{color:var(--c-success)}
.dgs-form-result[data-kind="error"]{color:var(--c-danger)}
.dgs-coll,.dgs-accordion{display:flex;flex-direction:column;gap:calc(var(--space-xs)*var(--d))}
.dgs-coll{border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md);background:var(--c-background)}
.dgs-coll-btn{width:100%;display:flex;justify-content:space-between;align-items:center;gap:var(--space-sm);font:inherit;font-weight:var(--fw-semibold);text-align:start;background:none;border:0;color:inherit;padding:calc(var(--space-sm)*var(--d)) calc(var(--space-md)*var(--d));cursor:pointer;border-radius:var(--radius-md)}
.dgs-coll-btn::after{content:"+";font-size:1.25rem;line-height:1}
.dgs-coll-btn[aria-expanded="true"]::after{content:"\\2212"}
.dgs-coll-body{padding:0 calc(var(--space-md)*var(--d)) calc(var(--space-md)*var(--d));display:flex;flex-direction:column;gap:calc(var(--space-sm)*var(--d))}
.dgs-modal-wrap{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;padding:var(--space-md);z-index:50}
.dgs-backdrop{position:absolute;inset:0;background:color-mix(in srgb,var(--c-text) 55%,transparent)}
.dgs-dialog{position:relative;display:flex;flex-direction:column;gap:var(--space-md);background:var(--c-background);color:var(--c-text);border-radius:var(--modal-radius);width:min(100%,var(--modal-w));max-height:calc(100vh - 2rem);overflow:auto;padding:var(--space-lg);box-shadow:var(--shadow-lg);border:var(--bw-thin) solid var(--c-border)}
.dgs-modal-wrap[data-size="sm"] .dgs-dialog{width:min(100%,calc(var(--modal-w)*.75))}
.dgs-modal-wrap[data-size="lg"] .dgs-dialog{width:min(100%,calc(var(--modal-w)*1.3))}
.dgs-dialog-head{display:flex;align-items:flex-start;justify-content:space-between;gap:var(--space-sm)}
.dgs-dialog-head h2{font-size:var(--fs-h4);line-height:var(--lh-h4)}
.dgs-toasts{position:fixed;inset-inline-end:var(--space-md);bottom:var(--space-md);display:flex;flex-direction:column;gap:var(--space-xs);z-index:60;max-width:min(24rem,calc(100vw - 2rem))}
.dgs-toast{display:flex;gap:var(--space-sm);align-items:flex-start;padding:var(--space-sm) var(--space-md);border-radius:var(--radius-md);background:var(--c-text);color:var(--c-background);box-shadow:var(--shadow-md);border-inline-start:var(--bw-thick) solid var(--tone);animation:dgs-in .2s ease-out}
.dgs-toast button{font:inherit;background:none;border:0;color:inherit;cursor:pointer;padding:0 var(--space-xs)}
.dgs-data{position:relative;min-width:0}
.dgs-data-state{display:none;padding:var(--space-lg);border:var(--bw-thin) dashed var(--c-border);border-radius:var(--radius-md);text-align:center;color:var(--c-muted-text)}
html[data-scenario="empty"] .dgs-data-body,html[data-scenario="error"] .dgs-data-body,html[data-scenario="loading"] .dgs-data-body{display:none}
html[data-scenario="empty"] .dgs-data-empty,html[data-scenario="error"] .dgs-data-error,html[data-scenario="loading"] .dgs-data-loading{display:block}
.dgs-data-error{color:var(--c-danger);border-color:var(--c-danger)}
.dgs-data-loading,.is-loading::after{background:linear-gradient(90deg,var(--c-surface),var(--c-border),var(--c-surface));background-size:200% 100%;animation:dgs-shimmer 1.2s linear infinite}
.dgs-data-loading{min-height:8rem;border-style:solid}
.is-loading{position:relative;min-height:4rem}
.is-loading>*{visibility:hidden}
.is-loading::after{content:"";position:absolute;inset:0;border-radius:var(--radius-md)}
.dgs-table-tools{display:flex;flex-wrap:wrap;gap:var(--space-sm);margin-bottom:var(--space-sm)}
.dgs-table-tools input{max-width:20rem}
.dgs-table-scroll{overflow-x:auto;border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md)}
.dgs-t{width:100%;border-collapse:collapse;font-size:var(--fs-small)}
.dgs-t caption{text-align:start;padding:var(--space-sm);font-weight:var(--fw-semibold);color:var(--c-muted-text)}
.dgs-t th,.dgs-t td{padding:calc(var(--space-sm)*var(--d)) calc(var(--space-md)*var(--d));text-align:start;border-bottom:var(--bw-thin) solid var(--c-border);overflow-wrap:normal}
.dgs-t th{background:var(--c-surface);font-weight:var(--fw-semibold)}
.dgs-t .al-center{text-align:center}.dgs-t .al-end{text-align:end}
.dgs-t.striped tbody tr:nth-child(even){background:var(--c-surface)}
.dgs-t th button{font:inherit;font-weight:inherit;background:none;border:0;color:inherit;cursor:pointer;padding:0}
.dgs-t th[aria-sort] button::after{content:" \\2195";color:var(--c-muted-text)}
.dgs-t th[aria-sort="ascending"] button::after{content:" \\25B2";color:var(--c-primary)}
.dgs-t th[aria-sort="descending"] button::after{content:" \\25BC";color:var(--c-primary)}
.dgs-t-empty td{text-align:center;color:var(--c-muted-text)}
.dgs-pager{display:flex;align-items:center;gap:var(--space-sm);margin-top:var(--space-sm);flex-wrap:wrap}
.dgs-chart{margin:0;display:flex;flex-direction:column;gap:var(--space-xs);min-width:0}
.dgs-chart-title{font-weight:var(--fw-semibold)}
.dgs-svg{width:100%;height:auto;display:block}
.dgs-svg-round{max-width:20rem;margin-inline:auto}
.dgs-ax{fill:var(--c-muted-text);font-size:12px;font-family:var(--font-body)}
.dgs-ax-title{fill:var(--c-text)}
.dgs-grid{stroke:var(--c-border);stroke-width:1;opacity:.6}
.dgs-axis{stroke:var(--c-muted-text);stroke-width:1}
.dgs-line{fill:none;stroke-width:2.5}
.dgs-slice{stroke:var(--c-background);stroke-width:2}
.dgs-legend{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:var(--space-xs) var(--space-md);font-size:var(--fs-small)}
.dgs-legend li{display:flex;align-items:center;gap:var(--space-xs)}
.dgs-sw{width:.8rem;height:.8rem;border-radius:2px;display:inline-block}
.dgs-controls{position:fixed;left:var(--space-sm);bottom:var(--space-sm);z-index:70;max-width:calc(100vw - 1rem);max-height:70vh;overflow:auto;background:var(--c-surface);color:var(--c-text);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md);box-shadow:var(--shadow-md);font-size:var(--fs-small)}
.dgs-controls summary{cursor:pointer;padding:var(--space-xs) var(--space-sm);font-weight:var(--fw-semibold)}
.dgs-controls-body{display:flex;flex-wrap:wrap;gap:var(--space-sm);padding:var(--space-sm);align-items:flex-end;max-width:36rem}
.dgs-controls label{display:flex;flex-direction:column;gap:2px}
.dgs-controls select,.dgs-controls input[type=text],.dgs-controls button{font:inherit;font-size:var(--fs-small);padding:2px var(--space-xs);background:var(--c-background);color:var(--c-text);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-sm)}
.dgs-controls .chk{flex-direction:row;align-items:center;gap:var(--space-xs)}
.dgs-showctl{position:fixed;left:var(--space-sm);bottom:var(--space-sm);z-index:70;font:inherit;font-size:var(--fs-caption);padding:2px var(--space-sm);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-sm);background:var(--c-surface);color:var(--c-text);cursor:pointer}
.dgs-fontnote{font-size:var(--fs-caption);color:var(--c-muted-text);padding:var(--space-sm);text-align:center}
html[data-wireframe="true"] .dgs-frame,html[data-wireframe="true"] .dgs-overlays{filter:grayscale(1)}
html[data-wireframe="true"] .dgs-avatar,html[data-wireframe="true"] .dgs-img{background-color:var(--c-surface)}
html[data-wireframe="true"] .dgs-img-label{font-style:italic}
.dgs-pins{position:absolute;top:0;left:0;width:0;height:0;z-index:65;pointer-events:none}
.dgs-pin{position:absolute;pointer-events:auto;transform:translate(-50%,-50%);min-width:1.6rem;height:1.6rem;padding:0 var(--space-xs);border-radius:var(--radius-full);border:var(--bw-medium) solid var(--c-background);background:var(--c-primary);color:var(--c-on-primary);font:inherit;font-size:var(--fs-small);font-weight:var(--fw-bold);line-height:1;cursor:pointer;box-shadow:var(--shadow-md)}
.dgs-pin[hidden]{display:none}
html[data-feedback="true"] [data-node]{cursor:crosshair}
.dgs-fb-hover{outline:var(--bw-medium) dashed var(--c-primary);outline-offset:-2px}
.dgs-fb{position:fixed;top:var(--space-sm);right:var(--space-sm);z-index:75;width:min(22rem,calc(100vw - 1rem));max-height:70vh;overflow:auto;display:flex;flex-direction:column;gap:var(--space-xs);padding:var(--space-sm);background:var(--c-surface);color:var(--c-text);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md);box-shadow:var(--shadow-md);font-size:var(--fs-small)}
.dgs-fb h2{font-size:var(--fs-h6);line-height:var(--lh-h6)}
.dgs-fb p{margin:0;color:var(--c-muted-text)}
.dgs-fb ol{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:var(--space-xs)}
.dgs-fb li{display:flex;flex-wrap:wrap;gap:var(--space-xs);align-items:flex-start;border-top:var(--bw-thin) solid var(--c-border);padding-top:var(--space-xs)}
.dgs-fb-text{flex:1 1 10rem;min-width:0}
.dgs-fb-actions{display:flex;flex-wrap:wrap;gap:var(--space-xs)}
.dgs-fb button,.dgs-fb-editor button{font:inherit;font-size:var(--fs-small);padding:2px var(--space-sm);background:var(--c-background);color:var(--c-text);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-sm);cursor:pointer}
.dgs-fb textarea,.dgs-fb-editor textarea{width:100%;font:inherit;font-size:var(--fs-small);background:var(--c-background);color:var(--c-text);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-sm);padding:var(--space-xs)}
.dgs-fb-editor{position:fixed;z-index:80;width:min(20rem,calc(100vw - 1rem));display:flex;flex-direction:column;gap:var(--space-xs);padding:var(--space-sm);background:var(--c-surface);color:var(--c-text);border:var(--bw-thin) solid var(--c-border);border-radius:var(--radius-md);box-shadow:var(--shadow-lg);font-size:var(--fs-small)}
.dgs-fb-editor label{font-weight:var(--fw-semibold)}
@keyframes dgs-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes dgs-shimmer{from{background-position:200% 0}to{background-position:-200% 0}}
html[data-motion="reduced"] *,html[data-motion="reduced"] *::before,html[data-motion="reduced"] *::after{animation-duration:.001ms!important;animation-iteration-count:1!important;transition-duration:.001ms!important}
@media (prefers-reduced-motion:reduce){html:not([data-motion="full"]) *,html:not([data-motion="full"]) *::before,html:not([data-motion="full"]) *::after{animation-duration:.001ms!important;animation-iteration-count:1!important;transition-duration:.001ms!important}}
@media print{.dgs-fb,.dgs-fb-editor,.dgs-pins,.dgs-controls,.dgs-showctl,.dgs-toasts,.dgs-nav-toggle,.dgs-menu-toggle,.dgs-modal-wrap{display:none!important}.dgs-frame{min-height:0;border:0!important}.dgs-coll-body[hidden]{display:flex!important}body{background:none}.dgs-card,.dgs-table-scroll,.dgs-chart{break-inside:avoid}}
"""

_NARROW = """
@container dgs (max-width:__NARROW__px){
.dgs-cols,.dgs-grid{grid-template-columns:minmax(0,1fr)!important}
.dgs-row.nowrap{flex-direction:column;align-items:stretch}
.dgs-sidemenu{width:100%}
.dgs-menu-toggle{display:inline-flex}
.dgs-sidemenu:not([data-open]) .dgs-menu-list{display:none}
.dgs-nav-toggle{display:inline-flex}
.dgs-navbar:not([data-open]) .dgs-nav-list{display:none}
.dgs-nav-list{width:100%;flex-direction:column}
.dgs-nav-extra{width:100%}
.dgs-dialog{padding:var(--space-md)}
}
@container dgs (max-width:__MEDIUM__px){
.dgs-grid.gc-3,.dgs-grid.gc-4,.dgs-grid.gc-5,.dgs-grid.gc-6{grid-template-columns:repeat(2,minmax(0,1fr))}
}
"""


def _generated() -> str:
    out = []
    for n in R.ALIGN:
        v = {"start": "flex-start", "end": "flex-end"}.get(n, n)
        out.append(f".al-{n}{{align-items:{v}}}")
    for n in R.JUSTIFY:
        v = {
            "start": "flex-start",
            "end": "flex-end",
            "between": "space-between",
            "around": "space-around",
        }.get(n, n)
        out.append(f".ju-{n}{{justify-content:{v}}}")
    for n in R.SPACE:
        out.append(
            f".g-{n}{{gap:calc(var(--space-{n})*var(--d))}}.p-{n}{{padding:calc(var(--space-{n})*var(--d))}}"
        )
        out.append(
            f".m-{n}{{margin-block:calc(var(--space-{n})*var(--d))}}.sp-{n}{{display:block;height:calc(var(--space-{n})*var(--d))}}"
        )
    out += [
        ".w-auto{width:auto}.w-full{width:100%}",
        ".w-narrow{width:100%;max-width:360px;margin-inline:auto}",
        ".w-medium{width:100%;max-width:640px;margin-inline:auto}",
        ".w-wide{width:100%;max-width:960px;margin-inline:auto}",
    ]
    for n in R.RADIUS:
        out.append(f".r-{n}{{border-radius:var(--radius-{n})}}")
    for n in R.SHADOW:
        out.append(f".sh-{n}{{box-shadow:var(--shadow-{n})}}")
    for r in R.ROLES:
        c = r.replace("_", "-")
        out.append(
            f".bg-{c}{{background:var(--c-{c});color:var(--c-on-{c})}}.fg-{c}{{color:var(--c-{c})}}"
        )
    for ratio in R.COLUMN_RATIOS:
        out.append(
            f".cols-{ratio}{{grid-template-columns:{' '.join(f'minmax(0,{p}fr)' for p in ratio.split('-'))}}}"
        )
    for n in range(1, 7):
        out.append(f".gc-{n}{{grid-template-columns:repeat({n},minmax(0,1fr))}}")
    for a in ("1-1", "4-3", "16-9", "3-1"):
        out.append(f".asp-{a}{{aspect-ratio:{a.replace('-', '/')}}}")
    roles = ("primary", "accent", "info", "success", "warning", "danger")
    for i, r in enumerate(roles):
        out.append(
            f".s{i}{{fill:var(--c-{r})}}.l{i}{{stroke:var(--c-{r})}}.w{i}{{background:var(--c-{r})}}"
        )
    out += [".ta-start{text-align:start}.ta-center{text-align:center}.ta-end{text-align:end}"]
    return "\n".join(out)


def build_css(narrow: int) -> str:
    media = _NARROW.replace("__NARROW__", str(narrow)).replace("__MEDIUM__", str(int(narrow * 1.6)))
    return _STATIC.strip() + "\n" + _generated() + "\n" + media.strip()
