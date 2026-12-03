<script setup>
    import Interface from "./Interface.vue";
    import Cite from "../builder/Cite.vue";
    import { defineAsyncComponent, markRaw } from 'vue';

    import { download_data, download_config, get_file_path, joinPaths } from "../../assets/js/file-util.js";

    import jsyaml from 'js-yaml';
    import loader from "@monaco-editor/loader";

    const Deploy = import.meta.env.DEV
        ? defineAsyncComponent(() => import('../builder/Deploy.vue'))
        : null;

    // Configure Monaco editor
    loader.config({ paths: { vs: 'https://unpkg.com/monaco-editor@0.33.0/min/vs' } }) // or local
    import editorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker';
    import jsonWorker from 'monaco-editor/esm/vs/language/json/json.worker?worker';

    self.MonacoEnvironment = {
        getWorker(_workerId, label) {
            switch (label) {
                case 'json': return new jsonWorker();
                // case 'yaml': new Worker(new URL('monaco-yaml/yaml.worker', import.meta.url));
                default: return new editorWorker();
            }
        }
    }
</script>

<script>


export default {
    props: {
        researcherTools: Boolean,
    },
    data() {
        return {
            data: null,
            config: null,

            dataEditor: null,
            configEditor: null,

            deploy_open: false,
            cite_open: false,
            advanced_open: false,
            dark_mode: false,
            selectedTemplate: '',

            dragging: {
                vertical: false,
                horizontal: false,
            },

            getDataValue: null,
            getConfigValue: null,
            setDataValue: null,
            setConfigValue: null,
        }
    },
    watch: {
        selectedTemplate(newValue) {
            const urlParams = new URLSearchParams(window.location.search);
            urlParams.set('t', newValue);
            window.history.replaceState(null, '', `${window.location.pathname}?${urlParams}`);
            this.load_builder(newValue);
        }
    },
    methods: {
        set_data(data) {
            this.data = data
            if (data != this.dataInput) {
                this.dataInput = JSON.stringify(data, null, 2)
            }
            this.setDataValue?.(this.dataInput)
        },
        async set_config(config) {
            let parsedYaml = jsyaml.load(config);
            await this.push_config(parsedYaml)
            if (parsedYaml != this.configInput) {
                this.configInput = jsyaml.dump(parsedYaml)
            }
            this.setConfigValue?.(config)
        },
        async push_config(config) {
            // Load language template
            const lang_code = config.language || 'en'
            const lang_template = `lang/${lang_code}.yml`
            let language_template = await download_config(lang_template).then((language_config) => {
                return jsyaml.load(language_config)
            })
            config.interface_text = Object.assign({}, language_template, config.interface_text);
            this.config = config
        },
        async compile() {
            let new_config = jsyaml.load(this.getConfigValue())
            await this.push_config(new_config)
            this.data = JSON.parse(this.getDataValue())
        },
        async update_editors() {
            var monaco_compile = this.compile
            return new Promise((resolve, reject) => {
                loader.init().then((monaco) => {
                    var dataValue = ""
                    const dataEditor = monaco.editor.create(document.getElementById('data-editor'), {
                        value: dataValue,
                        language: 'json',
                        minimap: { enabled: false },
                        automaticLayout: true,
                        theme: "vs-dark"
                    });
                    dataEditor.onDidChangeModelContent((e) => { dataValue = dataEditor.getValue(); });
                    const getDataValue = () => { return dataValue }
                    const setDataValue = (val) => { dataEditor.setValue(val) }

                    var configValue = ""
                    const configEditor = monaco.editor.create(document.getElementById('config-editor'), {
                        value: `${configValue}`,
                        language: 'yaml',
                        minimap: { enabled: false },
                        automaticLayout: true,
                        theme: "vs-dark"
                    });
                    configEditor.onDidChangeModelContent((e) => { configValue = configEditor.getValue(); });
                    const getConfigValue = () => { return configValue }
                    const setConfigValue = (val) => { configEditor.setValue(val) }

                    dataEditor.addAction({
                        id: "data-save", label: "",
                        keybindings: [ monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS ],
                        run: function () { monaco_compile() },
                    })
                    configEditor.addAction({
                        id: "config-save", label: "",
                        keybindings: [ monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS ],
                        run: function () { monaco_compile() },
                    })

                    resolve({ dataEditor, configEditor, getDataValue, getConfigValue, setDataValue, setConfigValue });
                }).catch((error) => {
                    reject(error);
                });
            });
        },
        toggle_advanced() {
            this.advanced_open = !this.advanced_open;
            if (this.advanced_open) this.$nextTick(() => {
                this.dataEditor?.layout();
                this.configEditor?.layout();
            });
        },
        toggle_deploy() {
            this.deploy_open = !this.deploy_open
        },
        toggle_cite() {
            this.cite_open = !this.cite_open
        },
        start_drag(type) {
            if (type == 'vertical') {
                this.dragging.vertical = true;
                $("#builder")[0].style.cursor = "ew-resize";
            } else if (type == 'horizontal') {
                this.dragging.horizontal = true;
                $("#editor")[0].style.cursor = "ev-resize";
            }
        },
        reset_col_sizes() {
            $("#builder")[0].style.gridTemplateColumns = '1fr 0fr 1fr'
            $("#editor")[0].style.gridAutoRows = '2fr 0fr 1fr'
        },
        end_drag() {
            this.dragging.vertical = false;
            this.dragging.horizontal = false;
            $("#builder")[0].style.cursor = "auto";
        },
        on_drag(e) {
            if (this.dragging.vertical) {
                const page = $("#builder")[0];
                const editor = $("#editor")[0];
                const editor_width = this.dragging.vertical ? e.clientX : editor.clientWidth;
                const dragbar_width = 5;

                let new_col_definition = [
                    editor_width,
                    dragbar_width,
                    window.innerWidth - dragbar_width - editor_width
                ].map(c => c.toString() + "px").join(" ");
                page.style.gridTemplateColumns = new_col_definition;
                e.preventDefault()
            } else if (this.dragging.horizontal) {
                const page = $("#editor")[0];
                const editor = $("#config-editor-container")[0];
                const submit_height = $('.submit-container')[0].clientHeight;
                const header_height = $('.header')[0].clientHeight;
                
                const editor_height = this.dragging.horizontal ? e.clientY - submit_height - header_height : editor.clientHeight;
                const dragbar_height = 5;

                let new_col_definition = [
                    editor_height,
                    dragbar_height,
                    window.innerHeight - dragbar_height - editor_height - submit_height - header_height
                ].map(c => c.toString() + "px").join(" "); 
                page.style.gridAutoRows = new_col_definition;
                e.preventDefault()
            }
        },
        templatesByTask(task) {
            return this.$templates.filter(d => d.task === task);
        },
        async load_builder(template_arg) {
            if (template_arg == null) {
                template_arg = 'demo_start'
            } 

            template_arg = template_arg.replace('demo_', 'demo/')
            
            const basePath = import.meta.env.BASE_URL;
            let template, file_path
            if (!template_arg.includes('http')) {
                template = joinPaths(basePath, `/templates/${template_arg}.yml`)
                file_path = joinPaths(basePath, `/data/${template_arg}.json`)
            } else {
                template = template_arg
                file_path = joinPaths(basePath, `/data/demo/start.json`)
            }
            
            this.selectedOption = template

            this.data = null
            this.config = null

            // Load config
            var local_config;
            await download_config(template).then((config) => {
                local_config = jsyaml.load(config)
                this.set_config(config)
            })

            if (local_config.default_data_link) {
                file_path = local_config.default_data_link
            }

            // Load data
            download_data(file_path).then((data) => {
                this.data = data
                this.set_data(this.data)
            })
        },
        highlight_container(i) {
            if (this.config.highlight_first_interface && i == 1) {
                return "adjudication-container-highlight"
            }
        }
    },
    mounted: async function() {
        if (this.researcherTools) {
            const { dataEditor, configEditor, getDataValue, getConfigValue, setDataValue, setConfigValue } = await this.update_editors();
            this.dataEditor = markRaw(dataEditor)
            this.configEditor = markRaw(configEditor)
            this.getDataValue = getDataValue
            this.getConfigValue = getConfigValue
            this.setDataValue = setDataValue
            this.setConfigValue = setConfigValue
        }

        const urlParams = new URLSearchParams(window.location.search);
        let template_arg = urlParams.get('t');
        // let file_path = get_file_path();
        
        this.load_builder(template_arg)

        // The redesigned workspace is CSS-grid-driven; no draggable splitter required.
    },
    beforeUnmount() {
        this.dataEditor?.dispose();
        this.configEditor?.dispose();
    },
    computed: {
        isViewable() {
            return this.$templates.some(d => d.path === this.config.template_name && d.hosted);
        },
        uniqueTasks() {
            return [...new Set(this.$templates.map(d => d.task))].sort();
        }
    }
}
</script>

<template>
    <div class="vipr-app" :class="{ 'vipr-dark': dark_mode }">
        <Deploy v-if="researcherTools" :deploy_open="deploy_open" :toggle_deploy="toggle_deploy" :config="config" :input_data="data" />
        <Cite v-if="researcherTools" :cite_open="cite_open" :toggle_cite="toggle_cite" :config="config" />

        <header class="vipr-topbar">
            <div class="vipr-brand"><span class="vipr-brand-symbol">◈</span><span>VIPR <small>Annotation workspace</small></span></div>
            <div class="vipr-header-actions">
                <button type="button" class="vipr-icon-btn" @click="dark_mode = !dark_mode" :aria-label="dark_mode ? 'Use light mode' : 'Use dark mode'" :title="dark_mode ? 'Light mode' : 'Dark mode'">
                    <i :class="dark_mode ? 'fa-solid fa-sun' : 'fa-solid fa-moon'"></i>
                </button>
                <button v-if="researcherTools" type="button" class="vipr-settings-btn" @click="toggle_advanced" :aria-expanded="advanced_open" aria-controls="vipr-advanced">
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
        <aside v-if="researcherTools" id="vipr-advanced" class="vipr-advanced" :class="{ 'is-open': advanced_open }" :aria-hidden="!advanced_open">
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
</template>

<style>
  @import '../../assets/css/vipr.css';
</style>
