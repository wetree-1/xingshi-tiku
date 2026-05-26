# 形势与政策 · 题库检索

本地搜题 + 新题上传 + 云端部署（Supabase + Streamlit Cloud）。

## 本地运行

双击 `run.bat` → http://localhost:8501

## 云端部署（约 15 分钟，¥0）

**我无法代你登录 GitHub / Supabase / Streamlit**（需你的账号与浏览器授权）。请按顺序：

| 步骤 | 操作 | 能否代劳 |
|------|------|----------|
| 1 | 代码上 GitHub | 见下方 A 或 B |
| 2 | Supabase 建库 | 你浏览器注册一次 |
| 3 | Streamlit 部署 | 你 GitHub 登录一次 |
| 4 | 发链接给同学 | 你复制网址 |

### A. 有 Git

```powershell
cd D:\题库检索
git init
git add .
git commit -m "题库检索云端版"
git branch -M main
git remote add origin https://github.com/你的用户名/xingshi-tiku.git
git push -u origin main
```

### B. 无 Git（当前电脑）

1. 双击 **`pack_for_github.bat`**
2. 打开 `dist\xingshi-tiku-github.zip`
3. https://github.com/new → 仓库名 `xingshi-tiku` → **Public**
4. **Add file → Upload files** → 拖入 zip 解压后的全部文件

### Supabase + Streamlit

详见 **`云端部署说明.md`**。Secrets 模板见 **`.streamlit/secrets.streamlit.cloud.toml`**。

## 审核口令

默认 `xszc2026`，请在云端 Secrets 中修改。
