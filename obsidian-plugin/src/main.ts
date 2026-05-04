import { App, ItemView, Plugin, PluginSettingTab, Setting, Notice, WorkspaceLeaf, requestUrl } from "obsidian";

const VIEW_TYPE = "vault-rag-related";

interface RagSettings {
  apiUrl: string;
  nResults: number;
  fileExtensions: string;
  includePaths: string;
  excludePaths: string;
}

const DEFAULT_SETTINGS: RagSettings = {
  apiUrl: "http://localhost:8000",
  nResults: 5,
  fileExtensions: ".md, .pdf, .txt",
  includePaths: "",
  excludePaths: "",
};

function parseList(raw: string): string[] {
  return raw.split(",").map((s) => s.trim()).filter(Boolean);
}

interface SearchResult {
  score: number;
  filename: string;
  file_path: string;
  page: number;
}

// ── Side panel view ──────────────────────────────────────────────────────────

class RelatedDocsView extends ItemView {
  private settings: RagSettings;
  private debounceTimer: ReturnType<typeof setTimeout> | null = null;

  constructor(leaf: WorkspaceLeaf, settings: RagSettings) {
    super(leaf);
    this.settings = settings;
  }

  getViewType() { return VIEW_TYPE; }
  getDisplayText() { return "관련 자료"; }
  getIcon() { return "book-open"; }

  async onOpen() {
    this.registerEvent(
      this.app.workspace.on("active-leaf-change", () => this.scheduleRefresh())
    );
    this.renderPlaceholder("파일을 열면 관련 자료가 여기 표시됩니다.");
  }

  onClose() {
    if (this.debounceTimer) clearTimeout(this.debounceTimer);
    return Promise.resolve();
  }

  updateSettings(settings: RagSettings) {
    this.settings = settings;
  }

  private scheduleRefresh() {
    if (this.debounceTimer) clearTimeout(this.debounceTimer);
    this.debounceTimer = setTimeout(() => this.refresh(), 400);
  }

  async refresh() {
    const file = this.app.workspace.getActiveFile();
    if (!file || file.extension !== "md") {
      this.renderPlaceholder("마크다운 파일을 열면 관련 자료를 찾습니다.");
      return;
    }

    const content = await this.app.vault.read(file);
    if (!content.trim()) {
      this.renderPlaceholder("파일 내용이 없습니다.");
      return;
    }

    this.renderLoading(file.basename);

    try {
      const resp = await requestUrl({
        url: `${this.settings.apiUrl}/search`,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: content.slice(0, 2000),
          n_results: this.settings.nResults,
          current_file: file.name,
        }),
        throw: false,
      });

      if (resp.status !== 200) {
        this.renderError(`서버 오류 (${resp.status}). 서버가 실행 중인지 확인하세요.`);
        return;
      }

      this.renderResults(file.basename, resp.json.results);
    } catch (e) {
      this.renderError("서버에 연결할 수 없습니다. FastAPI 서버를 시작하세요.");
    }
  }

  private getContainer() {
    const el = this.containerEl.children[1] as HTMLElement;
    el.empty();
    return el;
  }

  private renderPlaceholder(msg: string) {
    const el = this.getContainer();
    el.createEl("p", { text: msg, cls: "rag-placeholder" });
  }

  private renderLoading(filename: string) {
    const el = this.getContainer();
    el.createEl("p", { text: `"${filename}" 관련 자료 검색 중...`, cls: "rag-loading" });
  }

  private renderError(msg: string) {
    const el = this.getContainer();
    el.createEl("p", { text: msg, cls: "rag-error" });
  }

  private renderResults(filename: string, results: SearchResult[]) {
    const el = this.getContainer();

    el.createEl("div", { cls: "rag-header" }).createEl("span", {
      text: `"${filename}" 관련 자료 ${results.length}건`,
      cls: "rag-header-text",
    });

    if (!results.length) {
      el.createEl("p", { text: "관련 자료를 찾지 못했습니다.", cls: "rag-empty" });
      return;
    }

    for (const result of results) {
      const card = el.createDiv({ cls: "rag-card" });

      card.createEl("span", { text: result.filename, cls: "rag-filename" });
      card.createEl("span", {
        text: `${Math.round(result.score * 100)}%`,
        cls: "rag-score",
      });

      card.addEventListener("click", (e) => this.openResult(result, e.ctrlKey));

      card.addEventListener("mouseover", (event) => {
        if (!event.ctrlKey) return;
        const vaultBase = (this.app.vault.adapter as any).basePath as string;
        const filePath = result.file_path.replace(/\\/g, "/");
        const vaultNorm = vaultBase.replace(/\\/g, "/");
        if (!filePath.startsWith(vaultNorm)) return;
        const relative = filePath.slice(vaultNorm.length).replace(/^\//, "");
        this.app.workspace.trigger("hover-link", {
          event,
          source: VIEW_TYPE,
          hoverParent: card,
          targetEl: card,
          linktext: relative,
          sourcePath: relative,
        });
      });
    }
  }

  private async openResult(result: SearchResult, newPane = false) {
    const vaultBase = (this.app.vault.adapter as any).basePath as string;
    const filePath = result.file_path.replace(/\\/g, "/");
    const vaultNorm = vaultBase.replace(/\\/g, "/");

    if (filePath.startsWith(vaultNorm)) {
      const relative = filePath.slice(vaultNorm.length).replace(/^\//, "");
      const vFile = this.app.vault.getAbstractFileByPath(relative);
      if (vFile) {
        const isPdf = relative.toLowerCase().endsWith(".pdf");
        const linkText = isPdf && result.page > 0
          ? `${relative}#page=${result.page}`
          : relative;
        await this.app.workspace.openLinkText(linkText, "", newPane);
        return;
      }
    }

    await navigator.clipboard.writeText(result.file_path);
    new Notice(`경로 복사됨: ${result.filename}`);
  }
}

// ── Settings tab ─────────────────────────────────────────────────────────────

class RagSettingTab extends PluginSettingTab {
  plugin: RagPlugin;

  constructor(app: App, plugin: RagPlugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl("h2", { text: "Vault RAG 설정" });

    new Setting(containerEl)
      .setName("API 서버 주소")
      .setDesc("FastAPI 서버 URL")
      .addText((t) =>
        t.setValue(this.plugin.settings.apiUrl).onChange(async (v) => {
          this.plugin.settings.apiUrl = v;
          await this.plugin.saveSettings();
          this.plugin.refreshView();
        })
      );

    new Setting(containerEl)
      .setName("표시할 결과 수")
      .addSlider((s) =>
        s.setLimits(1, 20, 1)
          .setValue(this.plugin.settings.nResults)
          .setDynamicTooltip()
          .onChange(async (v) => {
            this.plugin.settings.nResults = v;
            await this.plugin.saveSettings();
          })
      );

    containerEl.createEl("h3", { text: "인제스트 설정" });

    new Setting(containerEl)
      .setName("파일 포맷")
      .setDesc("임베딩할 확장자 (쉼표 구분, 예: .md, .pdf, .txt)")
      .addText((t) =>
        t.setPlaceholder(".md, .pdf, .txt")
          .setValue(this.plugin.settings.fileExtensions)
          .onChange(async (v) => {
            this.plugin.settings.fileExtensions = v;
            await this.plugin.saveSettings();
          })
      );

    new Setting(containerEl)
      .setName("포함 폴더")
      .setDesc("이 폴더 아래만 인제스트 (쉼표 구분, 비어있으면 전체)")
      .addText((t) =>
        t.setPlaceholder("Notes/, Research/")
          .setValue(this.plugin.settings.includePaths)
          .onChange(async (v) => {
            this.plugin.settings.includePaths = v;
            await this.plugin.saveSettings();
          })
      );

    new Setting(containerEl)
      .setName("제외 폴더")
      .setDesc("인제스트에서 제외할 폴더 (쉼표 구분)")
      .addText((t) =>
        t.setPlaceholder("Archive/, Templates/")
          .setValue(this.plugin.settings.excludePaths)
          .onChange(async (v) => {
            this.plugin.settings.excludePaths = v;
            await this.plugin.saveSettings();
          })
      );

    new Setting(containerEl)
      .setName("Vault 인제스트")
      .setDesc("현재 설정으로 서버에 인제스트를 실행합니다.")
      .addButton((btn) =>
        btn.setButtonText("인제스트 실행")
          .setCta()
          .onClick(() => this.plugin.runIngest())
      );
  }
}

// ── Plugin ────────────────────────────────────────────────────────────────────

export default class RagPlugin extends Plugin {
  settings: RagSettings;
  private view: RelatedDocsView | null = null;

  async onload() {
    await this.loadSettings();

    this.registerView(VIEW_TYPE, (leaf) => {
      this.view = new RelatedDocsView(leaf, this.settings);
      return this.view;
    });

    this.addRibbonIcon("book-open", "관련 자료 패널 열기", () => this.activateView());

    this.addCommand({
      id: "open-related-docs",
      name: "관련 자료 패널 열기",
      callback: () => this.activateView(),
    });

    this.addCommand({
      id: "run-ingest",
      name: "Vault 인제스트 실행",
      callback: () => this.runIngest(),
    });

    this.addSettingTab(new RagSettingTab(this.app, this));

    if (this.app.workspace.layoutReady) {
      this.activateView();
    } else {
      this.app.workspace.onLayoutReady(() => this.activateView());
    }
  }

  async onunload() {
    this.app.workspace.detachLeavesOfType(VIEW_TYPE);
  }

  async activateView() {
    const existing = this.app.workspace.getLeavesOfType(VIEW_TYPE);
    if (existing.length) {
      this.app.workspace.revealLeaf(existing[0]);
      return;
    }
    const leaf = this.app.workspace.getRightLeaf(false);
    if (leaf) {
      await leaf.setViewState({ type: VIEW_TYPE, active: true });
      this.app.workspace.revealLeaf(leaf);
    }
  }

  refreshView() {
    if (this.view) this.view.updateSettings(this.settings);
  }

  async runIngest() {
    try {
      const resp = await requestUrl({
        url: `${this.settings.apiUrl}/ingest`,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vault_path: (this.app.vault.adapter as any).basePath,
          include_extensions: parseList(this.settings.fileExtensions),
          include_paths: parseList(this.settings.includePaths),
          exclude_paths: parseList(this.settings.excludePaths),
        }),
        throw: false,
      });
      if (resp.status === 200) {
        const { status } = resp.json;
        if (status === "already_running") {
          new Notice("인덱싱이 이미 진행 중입니다.");
        } else {
          new Notice("백그라운드 인덱싱 시작됨.");
        }
      } else {
        new Notice(`Ingest 실패 (${resp.status})`);
      }
    } catch {
      new Notice("서버에 연결할 수 없습니다.");
    }
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }
}
