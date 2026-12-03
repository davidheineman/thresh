#!/usr/bin/env python3
"""Apply the VIPR workspace-first UI update to a checkout of thresh/interface.
Run in the repository root on the redesign branch: python apply_redesign.py
"""
from pathlib import Path
import re, sys

root = Path.cwd()
builder = root / 'src/components/pages/Builder.vue'
interface = root / 'src/components/pages/Interface.vue'
css_dir = root / 'src/assets/css'
if not (builder.is_file() and interface.is_file() and css_dir.is_dir()):
    sys.exit('Error: run this script from the root of the interface repository.')

source = builder.read_text(encoding='utf-8')
if 'vipr-topbar' in source:
    sys.exit('The redesign appears to be applied already; no changes made.')
if 'created: async function()' not in source or '<template>' not in source:
    sys.exit('Builder.vue differs from the inspected version; refusing to overwrite it.')

source = source.replace('            cite_open: false,', '            cite_open: false,\n            advanced_open: false,\n            dark_mode: false,')
source = source.replace('        toggle_deploy() {', '''        toggle_advanced() {
            this.advanced_open = !this.advanced_open;
            if (this.advanced_open) this.$nextTick(() => {
                this.dataEditor?.layout();
                this.configEditor?.layout();
            });
        },
        toggle_deploy() {''')
# Monaco needs the editor elements to exist; mounted is the safe point for their initialization.
source = source.replace('    created: async function() {', '    mounted: async function() {')
source = source.replace("        window.addEventListener('resize', this.reset_col_sizes);", "        // The redesigned workspace is CSS-grid-driven; no draggable splitter required.")

new_template = '''<template>
    <div class="vipr-app" :class="{ 'vipr-dark': dark_mode }">
        <Deploy :deploy_open="deploy_open" :toggle_deploy="toggle_deploy" :config="config" :input_data="data" />
        <Cite :cite_open="cite_open" :toggle_cite="toggle_cite" :config="config" />

        <header class="vipr-topbar">
            <div class="vipr-brand"><span class="vipr-brand-symbol">◈</span><span>VIPR <small>Annotation workspace</small></span></div>
            <div class="vipr-header-actions">
                <button type="button" class="vipr-icon-btn" @click="dark_mode = !dark_mode" :aria-label="dark_mode ? 'Use light mode' : 'Use dark mode'" :title="dark_mode ? 'Light mode' : 'Dark mode'">
                    <i :class="dark_mode ? 'fa-solid fa-sun' : 'fa-solid fa-moon'"></i>
                </button>
                <button type="button" class="vipr-settings-btn" @click="toggle_advanced" :aria-expanded="advanced_open" aria-controls="vipr-advanced">
                    <i class="fa-solid fa-sliders"></i> <span>Advanced tools</span>
                </button>
            </div>
        </header>

        <section class="vipr-intro">
            <div>
                <span class="vipr-eyebrow">TEXT EVALUATION</span>
                <h1>{{ config?.template_label || 'Annotation workspace' }}</h1>
                <p>Select text in the source or target, then use the annotation panel to record your feedback.</p>
            </div>
        </section>

        <main class="vipr-main">
            <div v-if="config && data" class="vipr-preview">
                <div v-if="config.adjudication" class="vipr-adjudication">
                    <Interface v-for="idx in config.adjudication" :key="idx" :highlight="config.highlight_first_interface && idx == 1"
                        :input_data="{ data: data }" :consumed_config="{ config: config }" />
                </div>
                <Interface v-else :input_data="{ data: data }" :consumed_config="{ config: config }" />
            </div>
            <div v-else class="vipr-loading" role="status"><div class="spinner"></div><p>Loading annotation workspace…</p></div>
        </main>

        <div v-if="advanced_open" class="vipr-drawer-backdrop" @click="toggle_advanced"></div>
        <aside id="vipr-advanced" class="vipr-advanced" :class="{ 'is-open': advanced_open }" :aria-hidden="!advanced_open">
            <div class="vipr-drawer-heading">
                <div><span class="vipr-eyebrow">RESEARCHER TOOLS</span><h2>Workspace settings</h2></div>
                <button type="button" class="vipr-icon-btn" @click="toggle_advanced" aria-label="Close advanced tools"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <p class="vipr-drawer-help">Change the template or edit the underlying configuration and example data. These tools are hidden from the normal annotation workspace.</p>
            <label class="vipr-field-label" for="vipr-templates">Template</label>
            <select id="vipr-templates" v-model="selectedTemplate" class="vipr-select">
                <option value="">Choose a template…</option>
                <optgroup v-for="task in uniqueTasks" :key="task" :label="task">
                    <option v-for="template in templatesByTask(task)" :key="template.path" :value="template.path">{{ template.name }}</option>
                </optgroup>
            </select>
            <div class="vipr-editor-group">
                <label class="vipr-field-label">Annotation configuration · YAML</label>
                <div id="config-editor" class="vipr-code-editor"></div>
            </div>
            <div class="vipr-editor-group">
                <label class="vipr-field-label">Examples and raw data · JSON</label>
                <div id="data-editor" class="vipr-code-editor"></div>
            </div>
            <div class="vipr-drawer-buttons">
                <button type="button" class="vipr-primary" @click="compile">Apply changes</button>
                <button type="button" @click="toggle_deploy">Deploy</button>
                <button v-if="config?.citation" type="button" @click="toggle_cite">Citation</button>
            </div>
            <p class="vipr-drawer-help">Changes are applied to this preview. Use the existing deployment workflow to publish a configured interface.</p>
        </aside>
    </div>
</template>'''
source, n = re.subn(r'<template>[\s\S]*?</template>', lambda _: new_template, source, count=1)
assert n == 1
source = source.replace("@import '../../assets/css/editor.css';", "@import '../../assets/css/vipr.css';")
# Write the transformed files only after all inputs have been loaded and validated.

# Keep the original annotation engine, but mark the public-facing viewer too so it
# inherits the redesigned spacing and typography without exposing code editors.
viewer = root / 'src/components/pages/Viewer.vue'
v = viewer.read_text(encoding='utf-8')
v = v.replace('<main v-if="', '<main class="vipr-viewer vipr-app" v-if="', 1)
v = v.replace('<main v-else-if="', '<main class="vipr-viewer vipr-app" v-else-if="', 1)
v = v.replace('<main v-else>', '<main class="vipr-viewer vipr-app" v-else>', 1)
v = v.replace("@import '../../assets/css/viewer.css';", "@import '../../assets/css/viewer.css';\n  @import '../../assets/css/vipr.css';")


# Progressive enhancement to existing components instead of replacing their state logic.
hitbox = root / 'src/components/hitbox/HitBox.vue'
h = hitbox.read_text(encoding='utf-8')
h = h.replace('<section id="hit">', '<section id="hit" class="vipr-hitbox">', 1)
# The sketch treats source and target as peer cards, independent of the old
# opt-in display flag. Existing span selection and edit state are unchanged.
h = h.replace("return this.config.hasOwnProperty('display') && Object.values(this.config.display).includes('text-side-by-side') && this.source_exists() && this.target_exists()", "return this.source_exists() && this.target_exists()")


annotation = root / 'src/components/viewer/AnnotationViewer.vue'
a = annotation.read_text(encoding='utf-8')
a = a.replace('<section>', '<section class="vipr-annotation-panel">', 1)


# UTF-8 writes are essential on Windows systems whose default encoding is cp932.
# Atomic replacement also avoids leaving a truncated Vue file on encoding errors.
from os import replace
for path, content in [
    (builder, source),
    (viewer, v),
    (hitbox, h),
    (annotation, a),
    (css_dir / 'vipr.css', (Path(__file__).parent / 'vipr.css').read_text(encoding='utf-8')),
]:
    temp_path = path.with_name(path.name + '.vipr-tmp')
    temp_path.write_text(content, encoding='utf-8')
    replace(temp_path, path)
print('Applied VIPR redesign to Builder.vue, Viewer.vue, HitBox.vue, AnnotationViewer.vue and vipr.css')
print('Run npm install && npm run build, then npm run dev to inspect the result.')
