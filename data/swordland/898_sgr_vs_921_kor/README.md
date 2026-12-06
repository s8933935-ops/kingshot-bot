# #898 [SGR] vs #921 [KOR] 聖剣頂上リーグ ポータル正本データ

- **目的**: `#898 [SGR] 軍団1`（ゲーム内実測：参戦26名・控え8名）vs `#921 [KOR] 軍団1`（Top 30）聖剣頂上リーグ 作戦ポータル（`web_apps/sgr_vs_kor_guide/index.html`）を再ビルドするための正本スコア・4言語（`ja` / `en` / `ar` / `tr`）翻訳バンドルの格納先。
- **更新日**: 2026-12-06（BlueStacks ゲーム内実画面より参戦26名・控え8名を全階級100%検算済み＋MightPulse API 最新再算出・34/34名照合完了）
- **含まれるファイル**:
  - `sgr_vs_kor_scores.json`: `scripts/pvp_two_axis_scorer.py`＋実戦名簿照合による戦力・PCS・DTV集計データ
  - `comparison_report.md`: 日本語 対戦比較表 ＆ 戦術分析レポート
  - `i18n_ja_source.json`: 日本語マスター翻訳バンドル
  - `i18n_en.json`: 英語翻訳バンドル
  - `i18n_ar.json`: アラビア語（RTL）翻訳バンドル
  - `i18n_tr.json`: トルコ語翻訳バンドル
- **再ビルド方法**:
  ```bash
  python scripts/build_sgr_vs_kor_portal_html.py
  ```
