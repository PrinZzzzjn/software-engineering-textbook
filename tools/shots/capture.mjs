/**
 * 教材效果图截图脚本。
 *
 * 用法：
 *   node tools/shots/capture.mjs 15     第 15 章组件效果图
 *   node tools/shots/capture.mjs 19     第 19 章基础版/美化版效果图
 *   node tools/shots/capture.mjs        全部
 *
 * 复用 build/pdf-toolchain 里的 puppeteer-core 与本机 Edge（与 mermaid 渲染同款），
 * 自己启动 Streamlit 应用，出图后清理进程。
 */
import {createRequire} from "node:module";
import {spawn} from "node:child_process";
import {mkdirSync, mkdtempSync, readFileSync, rmSync} from "node:fs";
import {tmpdir} from "node:os";
import path from "node:path";
import {fileURLToPath} from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "../..");
const TOOLCHAIN = path.join(REPO_ROOT, "build", "pdf-toolchain");
const require = createRequire(path.join(TOOLCHAIN, "package.json"));
const puppeteer = require("puppeteer-core");
const pptrConfig = JSON.parse(readFileSync(path.join(TOOLCHAIN, "pptr.json"), "utf8"));

const FIGURES = path.join(REPO_ROOT, "软件工程实践-2.0", "figures");
const HIDE_CSS = `
  [data-testid="stToolbar"], [data-testid="stDecoration"],
  [data-testid="stStatusWidget"], [data-testid="stAppDeployButton"],
  #MainMenu, header[data-testid="stHeader"] { display: none !important; }
  /* 放大截图中的文字，使其在 Word 版心宽度下接近正文可读大小 */
  html, body, [class*="st-"] { font-size: 30px !important; }
  p, label, span, li, div, input, textarea, button, [data-baseweb="select"] * { font-size: 30px !important; line-height: 1.45 !important; }
  [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label,
  [data-testid="stMarkdownContainer"] p, [data-testid="stCaptionContainer"] p { font-size: 30px !important; }
  [data-testid="stMetricValue"] { font-size: 3.2rem !important; }
  [data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] label { font-size: 1.2rem !important; }
  .stDataFrame, [data-testid="stDataFrame"], [data-testid="stTable"] { font-size: 26px !important; }
  /* dataframe 画布文字不受 CSS font-size 影响，用 zoom 补偿 */
  [data-testid="stDataFrame"] { zoom: 1.35 !important; }
  [data-testid="stJson"] { zoom: 1.35 !important; }
  h1 { font-size: 2.8rem !important; }
  h2 { font-size: 2.1rem !important; }
  h3, [data-testid="stSubheader"] { font-size: 1.8rem !important; }
  /* 放宽输入控件高度，避免字大后拥挤 */
  [data-baseweb="input"] input, [data-baseweb="select"] > div { min-height: 62px !important; }
  .stButton button, .stFormSubmitButton button { min-height: 62px !important; padding: 0.6rem 1.1rem !important; font-size: 30px !important; }
  /* 收紧页面边距，让内容占满画面 */
  .block-container { padding-top: 2rem !important; padding-bottom: 1rem !important; max-width: 100% !important; }
`;
const PYTHON = process.env.PYTHON || "python";

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const procs = [];

async function healthOk(port) {
    try {
        const res = await fetch(`http://127.0.0.1:${port}/_stcore/health`);
        return res.ok && (await res.text()).trim() === "ok";
    } catch {
        return false;
    }
}

async function waitHealth(port, timeoutMs = 60000) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
        if (await healthOk(port)) return;
        await wait(500);
    }
    throw new Error(`服务未就绪：http://127.0.0.1:${port}/_stcore/health`);
}

function launchApp(dir, args, env = {}) {
    const child = spawn(PYTHON, args, {
        cwd: dir,
        env: {...process.env, ...env},
        stdio: ["ignore", "pipe", "pipe"],
        windowsHide: true,
    });
    let log = "";
    child.stdout.on("data", (data) => { log += data; });
    child.stderr.on("data", (data) => { log += data; });
    child.log = () => log;
    procs.push(child);
    return child;
}

async function launchStreamlit(dir, appFile, port, env = {}) {
    if (await healthOk(port)) {
        throw new Error(`端口 ${port} 已被占用，先停止旧进程再出图`);
    }
    const child = launchApp(dir, [
        "-m", "streamlit", "run", appFile,
        "--server.port", String(port),
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
    ], env);
    try {
        await waitHealth(port);
    } catch (error) {
        console.error(child.log());
        throw error;
    }
    return child;
}

async function newPage(browser, height = 900) {
    const page = await browser.newPage();
    await page.setViewport({width: 1440, height, deviceScaleFactor: 2});
    return page;
}

async function setInput(page, ariaLabel, value) {
    const selector = `input[aria-label="${ariaLabel}"]`;
    await page.waitForSelector(selector, {timeout: 10000});
    await page.click(selector, {clickCount: 3});
    await page.keyboard.press("Backspace");
    await page.type(selector, value, {delay: 20});
    // 确保 React/Streamlit 受控输入拿到值
    await page.evaluate((sel, val) => {
        const el = document.querySelector(sel);
        if (!el) return;
        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        setter.call(el, val);
        el.dispatchEvent(new Event("input", {bubbles: true}));
        el.dispatchEvent(new Event("change", {bubbles: true}));
    }, selector, value);
}

async function loginIfNeeded(page, readyText = null) {
    let username = await page.$('input[aria-label="用户名"]');
    if (!username) {
        try {
            await page.waitForSelector('input[aria-label="用户名"]', {timeout: 15000});
        } catch {
            return false; // 15 秒内没出现登录表单，视为已登录
        }
    }
    await wait(1500);
    await setInput(page, "用户名", "admin");
    await setInput(page, "密码", "admin123");
    const clicked = await page.evaluate(() => {
        const form = document.querySelector('form[data-testid="stForm"]');
        const btn = form?.querySelector('button[kind="secondaryFormSubmit"], button')
            || [...document.querySelectorAll("button")]
                .find((item) => item.innerText.replace(/\s/g, "").includes("登录"));
        if (!btn) return false;
        btn.click();
        return true;
    });
    if (!clicked) await page.keyboard.press("Enter");

    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
        await wait(1000);
        const hasLogin = await page.$('input[aria-label="用户名"]');
        if (!hasLogin) {
            if (!readyText) return true;
            const hasReady = await page.evaluate(
                (t) => document.body.innerText.includes(t), readyText,
            );
            if (hasReady) return true;
            // 表单消失但目标内容还没出来（rerun 中间态），继续等
        }
    }
    const body = await page.evaluate(() => document.body.innerText.slice(0, 800));
    throw new Error(`登录未生效，页面仍停留在登录态：\n${body}`);
}

async function shot(page, url, outPath, {height = 900, login = false, readyText = null} = {}) {
    mkdirSync(path.dirname(outPath), {recursive: true});
    await page.setViewport({width: 1440, height, deviceScaleFactor: 2});
    try {
        await page.goto(url, {waitUntil: "networkidle2", timeout: 60000});
        if (login) await loginIfNeeded(page, readyText);
        if (readyText) {
            await page.waitForFunction(
                (text) => document.body.innerText.includes(text),
                {timeout: 30000},
                readyText,
            );
        }
        await page.addStyleTag({content: HIDE_CSS});
        await wait(400);
        const clipHeight = await page.evaluate((maxHeight) => {
            const container = document.querySelector("div.block-container")
                || document.querySelector('section[data-testid="stMain"]');
            const last = container ? container.lastElementChild : null;
            const bottom = last
                ? Math.ceil(last.getBoundingClientRect().bottom)
                : window.innerHeight;
            return Math.min(maxHeight, Math.max(bottom + 24, 300));
        }, height);
        await page.screenshot({
            path: outPath,
            clip: {x: 0, y: 0, width: 1440, height: clipHeight},
        });
        console.log(`  → ${path.relative(REPO_ROOT, outPath)}`);
    } catch (error) {
        const dump = outPath.replace(/\.png$/, ".error.png");
        await page.screenshot({path: dump}).catch(() => {});
        const body = await page.evaluate(() => document.body.innerText.slice(0, 500)).catch(() => "");
        throw new Error(`${url} 截图失败：${error.message}\n页面文本：${body}\n现场：${dump}`);
    }
}

async function capture15(browser) {
    console.log("第 15 章：组件效果图");
    const appDir = path.join(__dirname, "apps");
    await launchStreamlit(appDir, "15_组件演示.py", 8515);
    const outDir = path.join(FIGURES, "15");
    const page = await newPage(browser);
    const base = "http://127.0.0.1:8515/";
    await shot(page, `${base}?section=inputs`, path.join(outDir, "15-2-输入组件.png"), {
        height: 900,
        readyText: "执勤日期",
    });
    await shot(page, `${base}?section=display`, path.join(outDir, "15-3-展示组件.png"), {
        height: 900,
        readyText: "展示组件",
    });
    await shot(page, `${base}?section=containers`, path.join(outDir, "15-4-容器组件.png"), {
        height: 900,
        readyText: "高级筛选",
    });
    await page.close();
}

async function waitBackend(url, timeoutMs = 60000) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
        try {
            const res = await fetch(url);
            if (res.ok) return;
        } catch {
            // 还没起来
        }
        await wait(500);
    }
    throw new Error(`后端未就绪：${url}`);
}

async function seedRecords(baseUrl) {
    const loginRes = await fetch(`${baseUrl}/users/login`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({username: "admin", password: "admin123"}),
    });
    if (!loginRes.ok) throw new Error(`造数登录失败：${loginRes.status}`);
    const {access_token} = await loginRes.json();

    const pad = (value) => String(value).padStart(2, "0");
    const hours = [6, 10, 14, 18];
    const records = [];
    for (let month = 1; month <= 12; month += 1) {
        [5, 18].forEach((day, index) => {
            const hour = hours[(month + index) % hours.length];
            records.push({
                personnel_certificate_number: "P001",
                workstation_id: "W001",
                start_time: `2026-${pad(month)}-${pad(day)}T${pad(hour)}:00:00`,
                end_time: `2026-${pad(month)}-${pad(day)}T${pad(hour + 4)}:00:00`,
                status: "normal",
            });
        });
    }
    for (const month of [2, 4, 6, 8, 10, 12]) {
        records.push({
            personnel_certificate_number: "P002",
            workstation_id: "W002",
            start_time: `2026-${pad(month)}-08T09:00:00`,
            end_time: `2026-${pad(month)}-08T13:00:00`,
            status: "normal",
        });
    }
    for (const record of records) {
        const res = await fetch(`${baseUrl}/duty-records`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${access_token}`,
            },
            body: JSON.stringify(record),
        });
        if (!res.ok) {
            throw new Error(`新增执勤记录失败（${res.status}）：${await res.text()}`);
        }
    }
    console.log(`  ✓ 扩充演示数据：${records.length} 条（临时库）`);
}

async function portInUse(url) {
    try {
        await fetch(url, {signal: AbortSignal.timeout(1500)});
        return true;
    } catch {
        return false;
    }
}


async function capture14(browser) {
    console.log("第 14 章：最小页面效果图");
    const appDir = path.join(__dirname, "apps");
    await launchStreamlit(appDir, "14_最小页面.py", 8514);
    const outDir = path.join(FIGURES, "14");
    const page = await newPage(browser);
    await shot(page, "http://127.0.0.1:8514/", path.join(outDir, "14-3-最小页面运行效果.png"), {
        height: 900, readyText: "按钮累计点击次数",
    });
    await page.close();
}

async function capture16(browser) {
    console.log("第 16 章：数据展示三态效果图");
    const appDir = path.join(__dirname, "apps");
    await launchStreamlit(appDir, "16_数据展示.py", 8516);
    const outDir = path.join(FIGURES, "16");
    const page = await newPage(browser);
    await shot(page, "http://127.0.0.1:8516/?section=list", path.join(outDir, "16-2-正常列表状态.png"), {
        height: 900, readyText: "共 3 条",
    });
    await shot(page, "http://127.0.0.1:8516/?section=empty", path.join(outDir, "16-3-空数据状态.png"), {
        height: 900, readyText: "暂无单位数据",
    });
    await shot(page, "http://127.0.0.1:8516/?section=error", path.join(outDir, "16-4-错误状态.png"), {
        height: 900, readyText: "无法连接后端服务",
    });
    await page.close();
}

async function capture18(browser) {
    console.log("第 18 章：数据编辑与状态效果图");
    const appDir = path.join(__dirname, "apps");
    await launchStreamlit(appDir, "18_数据编辑.py", 8518);
    const outDir = path.join(FIGURES, "18");
    const page = await newPage(browser);
    await shot(page, "http://127.0.0.1:8518/?section=edit", path.join(outDir, "18-2-编辑回填表单.png"), {
        height: 1000, readyText: "保存修改",
    });
    await shot(page, "http://127.0.0.1:8518/?section=delete", path.join(outDir, "18-3-删除确认提示.png"), {
        height: 900, readyText: "确认删除",
    });
    await page.close();
}

async function shotUrl(browser, url, outPath, {height = 1400, readyText = null, login = true} = {}) {
    const page = await newPage(browser);
    await shot(page, url, outPath, {height, login, readyText});
    await page.close();
}

async function capture17(browser) {
    console.log("第 17 章：多页面与登录守卫效果图");
    const refRoot = path.join(REPO_ROOT, "项目参考");
    const tmp = mkdtempSync(path.join(tmpdir(), "duty-shots-"));
    const dbUrl = "sqlite:///" + path.join(tmp, "shots.db").replace(/\\/g, "/");
    try {
        if (await portInUse("http://127.0.0.1:8000/health")) {
            throw new Error("端口 8000 已被占用，先停止旧后端再出图");
        }
        const backend = launchApp(path.join(refRoot, "duty-simplified"),
            ["-m", "uvicorn", "main:app", "--port", "8000"], {DATABASE_URL: dbUrl});
        try { await waitBackend("http://127.0.0.1:8000/health"); } catch (e) { console.error(backend.log()); throw e; }

        await launchStreamlit(path.join(refRoot, "duty_frontend_basic"), "app.py", 8502);
        const outDir = path.join(FIGURES, "17");

        // 登录守卫：未登录直接访问页面
        const page = await newPage(browser);
        await shot(page, encodeURI("http://127.0.0.1:8502/部门管理"), path.join(outDir, "17-2-登录守卫拦截.png"), {
            height: 1200, login: false, readyText: "请使用系统账号登录",
        });
        await page.close();

        // 登录后多页面（单位管理）
        await shotUrl(browser, encodeURI("http://127.0.0.1:8502/部门管理"),
            path.join(outDir, "17-3-单位管理多页面.png"),
            {height: 1400, login: true, readyText: "单位管理"});

        // 窄屏布局（同一页面，窄视口）
        const narrow = await browser.newPage();
        await narrow.setViewport({width: 900, height: 1400, deviceScaleFactor: 2});
        await narrow.goto(encodeURI("http://127.0.0.1:8502/部门管理"), {waitUntil: "networkidle2", timeout: 60000});
        await loginIfNeeded(narrow, "单位管理");
        await narrow.addStyleTag({content: HIDE_CSS});
        await wait(400);
        const clipHeight = await narrow.evaluate((maxHeight) => {
            const container = document.querySelector("div.block-container") || document.querySelector('section[data-testid="stMain"]');
            const last = container ? container.lastElementChild : null;
            const bottom = last ? Math.ceil(last.getBoundingClientRect().bottom) : window.innerHeight;
            return Math.min(maxHeight, Math.max(bottom + 24, 300));
        }, 1400);
        mkdirSync(outDir, {recursive: true});
        await narrow.screenshot({path: path.join(outDir, "17-4-窄屏布局效果.png"), clip: {x:0,y:0,width:900,height:clipHeight}});
        console.log('  → 软件工程实践-2.0/figures/17/17-4-窄屏布局效果.png');
        await narrow.close();
    } finally {
        for (const child of procs) { if (!child.killed && child.exitCode === null) child.kill(); }
        procs.length = 0;
        await wait(1000);
        try { rmSync(tmp, {recursive: true, force: true}); } catch (e) { console.warn(`  ! 临时目录未清理：${tmp}`); }
    }
}

async function capture20(browser) {
    console.log("第 20 章：成品页面效果图");
    const refRoot = path.join(REPO_ROOT, "项目参考");
    const tmp = mkdtempSync(path.join(tmpdir(), "duty-shots-"));
    const dbUrl = "sqlite:///" + path.join(tmp, "shots.db").replace(/\\/g, "/");
    try {
        if (await portInUse("http://127.0.0.1:8000/health")) {
            throw new Error("端口 8000 已被占用，先停止旧后端再出图");
        }
        const backend = launchApp(path.join(refRoot, "duty-simplified"),
            ["-m", "uvicorn", "main:app", "--port", "8000"], {DATABASE_URL: dbUrl});
        try { await waitBackend("http://127.0.0.1:8000/health"); } catch (e) { console.error(backend.log()); throw e; }
        await seedRecords("http://127.0.0.1:8000");

        await launchStreamlit(path.join(refRoot, "duty_frontend"), "app.py", 8501);
        const outDir = path.join(FIGURES, "20");

        // 登录页
        await shotUrl(browser, "http://127.0.0.1:8501/", path.join(outDir, "20-2-登录页.png"),
            {height: 1200, login: false, readyText: "请使用系统账号登录"});
        // 首页（登录后）
        await shotUrl(browser, "http://127.0.0.1:8501/", path.join(outDir, "20-3-首页导航.png"),
            {height: 1400, login: true, readyText: "单位管理"});
        // 单位管理成品页
        await shotUrl(browser, encodeURI("http://127.0.0.1:8501/部门管理"),
            path.join(outDir, "20-4-单位管理成品页.png"),
            {height: 1500, login: true, readyText: "单位管理"});
        // 统计页成品
        await shotUrl(browser, encodeURI("http://127.0.0.1:8501/数据统计"),
            path.join(outDir, "20-5-数据统计成品页.png"),
            {height: 1800, login: true, readyText: "24 小时执勤分布"});
    } finally {
        for (const child of procs) { if (!child.killed && child.exitCode === null) child.kill(); }
        procs.length = 0;
        await wait(1000);
        try { rmSync(tmp, {recursive: true, force: true}); } catch (e) { console.warn(`  ! 临时目录未清理：${tmp}`); }
    }
}
async function capture19(browser) {
    console.log("第 19 章：基础版/美化版效果图");
    const refRoot = path.join(REPO_ROOT, "项目参考");
    const tmp = mkdtempSync(path.join(tmpdir(), "duty-shots-"));
    const dbUrl = "sqlite:///" + path.join(tmp, "shots.db").replace(/\\/g, "/");
    try {
        if (await portInUse("http://127.0.0.1:8000/health")) {
            throw new Error("端口 8000 已被占用，先停止旧后端再出图");
        }
        const backend = launchApp(
            path.join(refRoot, "duty-simplified"),
            ["-m", "uvicorn", "main:app", "--port", "8000"],
            {DATABASE_URL: dbUrl},
        );
        try {
            await waitBackend("http://127.0.0.1:8000/health");
        } catch (error) {
            console.error(backend.log());
            throw error;
        }
        await seedRecords("http://127.0.0.1:8000");

        await launchStreamlit(path.join(refRoot, "duty_frontend_basic"), "app.py", 8502);
        await launchStreamlit(path.join(refRoot, "duty_frontend"), "app.py", 8501);

        const outDir = path.join(FIGURES, "19");
        const page = await newPage(browser);
        await shot(page, "http://127.0.0.1:8502/", path.join(outDir, "19-1-基础版首页.png"), {
            height: 1400,
            login: true,
            readyText: "系统功能",
        });
        await shot(page, "http://127.0.0.1:8501/", path.join(outDir, "19-2-美化版首页.png"), {
            height: 1400,
            login: true,
            readyText: "单位管理",
        });
        await shot(page, encodeURI("http://127.0.0.1:8501/数据统计"),
            path.join(outDir, "19-3-美化版统计页.png"), {
                height: 1800,
                login: true,
                readyText: "24 小时执勤分布",
            });
        await page.close();
    } finally {
        for (const child of procs) {
            if (!child.killed && child.exitCode === null) child.kill();
        }
        procs.length = 0;
        await wait(1000);
        try {
            rmSync(tmp, {recursive: true, force: true});
        } catch (error) {
            console.warn(`  ! 临时目录未清理：${tmp}（${error.code}）`);
        }
    }
}

async function main() {
    const target = process.argv[2] || "all";
    const browser = await puppeteer.launch({
        executablePath: pptrConfig.executablePath,
        headless: true,
        args: ["--no-sandbox", "--disable-dev-shm-usage", ...(pptrConfig.args || [])],
        defaultViewport: null,
    });
    try {
        if (target === "14" || target === "all") await capture14(browser);
        if (target === "15" || target === "all") await capture15(browser);
        if (target === "16" || target === "all") await capture16(browser);
        if (target === "18" || target === "all") await capture18(browser);
        if (target === "19" || target === "all") await capture19(browser);
        if (target === "17" || target === "all") await capture17(browser);
        if (target === "20" || target === "all") await capture20(browser);
    } finally {
        await browser.close().catch(() => {});
        for (const child of procs) {
            if (!child.killed && child.exitCode === null) child.kill();
        }
    }
}

main().catch((error) => {
    console.error(error.stack || error.message);
    process.exitCode = 1;
});
