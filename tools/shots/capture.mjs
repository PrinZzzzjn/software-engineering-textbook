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
import {mkdirSync, readFileSync} from "node:fs";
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

async function loginIfNeeded(page) {
    const username = await page.$('input[aria-label="用户名"]');
    if (!username) return false;
    await username.click({clickCount: 3});
    await username.type("admin");
    const password = await page.$('input[aria-label="密码"]');
    await password.click({clickCount: 3});
    await password.type("admin123");
    await page.evaluate(() => {
        const button = [...document.querySelectorAll("button")]
            .find((item) => item.innerText.replace(/\s/g, "").includes("登录"));
        if (!button) throw new Error("找不到登录按钮");
        button.click();
    });
    await page.waitForFunction(
        () => document.body.innerText.includes("退出登录"),
        {timeout: 15000},
    );
    return true;
}

async function shot(page, url, outPath, {height = 900, login = false, readyText = null} = {}) {
    mkdirSync(path.dirname(outPath), {recursive: true});
    await page.setViewport({width: 1440, height, deviceScaleFactor: 2});
    try {
        await page.goto(url, {waitUntil: "networkidle2", timeout: 60000});
        if (login) await loginIfNeeded(page);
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
        throw new Error(`${url} 截图失败：${error.message}（现场：${dump}）`);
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

async function capture19() {
    throw new Error("第 19 章截图在 Task 3 实现");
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
        if (target === "15" || target === "all") await capture15(browser);
        if (target === "19" || target === "all") await capture19(browser);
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
