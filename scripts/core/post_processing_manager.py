#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
后处理验证管理器
负责在翻译完成后自动运行格式验证，并将结果记录到日志和CSV文件中
"""

import os
import csv
import logging
from typing import Dict, List, Optional
from datetime import datetime
from pathlib import Path

from scripts.utils.post_process_validator import PostProcessValidator, ValidationResult, ValidationLevel
from scripts.app_settings import GAME_PROFILES
from scripts.utils import i18n
from scripts.utils.quote_extractor import QuoteExtractor
from scripts.core.loc_parser import parse_loc_file
from scripts.core.localization_validation import read_validation_entries
from scripts.core import surviving_mars_csv


class PostProcessingManager:
    """后处理验证管理器"""
    
    def __init__(self, game_profile: dict, output_folder: str, source_root: Optional[str] = None):
        """
        初始化后处理验证管理器
        
        Args:
            game_profile: 游戏配置信息
            output_folder: 输出文件夹路径
        """
        self.game_profile = game_profile
        self.output_folder = output_folder
        self.source_root = Path(source_root).resolve() if source_root else None
        self.game_id = game_profile.get("id", "")
        # 优先使用配置中的 name，其次回退到 id
        self.game_name = game_profile.get("name") or game_profile.get("display_name") or game_profile.get("id") or "Unknown Game"
        self.validator = PostProcessValidator()
        self.logger = logging.getLogger(__name__)

        # 解析并规范化游戏键（转换成验证器需要的数字键 "1"~"5"）
        self.normalized_game_key = self._resolve_game_key(self.game_id)
        self._reset_validation_state()

    def _reset_validation_state(self) -> None:
        
        # 验证结果统计
        self.total_files = 0
        self.valid_files = 0
        self.files_with_issues = 0
        self.total_errors = 0
        self.parse_errors = 0
        self.validation_failures = 0
        # None until the output scan finishes; False only when it found no files.
        self.found_output = None
        self.total_warnings = 0
        self.total_info = 0
        
        # 详细的验证结果
        self.validation_results: Dict[str, List[ValidationResult]] = {}
    
    def run_validation(
        self,
        target_lang: dict,
        source_lang: dict,
        dynamic_valid_tags: Optional[List[str]] = None,
        source_root: Optional[str] = None,
    ) -> bool:
        """
        运行后处理验证
        
        Args:
            target_lang: 目标语言信息
            source_lang: 源语言信息
            dynamic_valid_tags: 动态生成的有效标签列表，用于覆盖默认规则
            
        Returns:
            bool: 验证是否成功完成
        """
        try:
            if source_root:
                self.source_root = Path(source_root).resolve()
            self._reset_validation_state()
            # 启动验证
            self.logger.info(i18n.t("post_processing_start"))
            self.logger.info(i18n.t("post_processing_game", game_name=self.game_name))
            
            # 输出验证级别说明
            self._log_validation_levels_explanation()
            
            # 扫描翻译后的文件
            translated_files = self._scan_translated_files(target_lang)
            self.total_files = len(translated_files)
            self.found_output = bool(translated_files)
            
            if not translated_files:
                raise ValueError("No translated files were found for final validation.")
            
            self.logger.info(i18n.t("post_processing_scanning", file_count=self.total_files))
            
            # 验证每个文件
            for file_path in translated_files:
                self._validate_single_file(file_path, target_lang, source_lang, dynamic_valid_tags=dynamic_valid_tags)
            
            # 输出验证摘要
            self._log_validation_summary()
            
            # 生成详细 CSV 报告
            self._generate_validation_report(target_lang)
            
            self.logger.info(i18n.t("post_processing_validation_complete"))
            return self.parse_errors == 0 and self.validation_failures == 0
            
        except Exception as e:
            self.logger.error(i18n.t("post_processing_validation_error", error=str(e)))
            return False

    def _resolve_game_key(self, game_id: str) -> str:
        """将配置中的字符串ID（如 'victoria3'）映射到验证器使用的数字键（'1'~'5'）。"""
        if not game_id:
            return ""
        # 直接匹配：若传入已经是'1'~'5'
        if game_id in {"1", "2", "3", "4", "5", "6", "7"}:
            return game_id
        # 通过 GAME_PROFILES 反查
        try:
            for numeric_key, profile in GAME_PROFILES.items():
                if profile.get("id") == game_id:
                    return numeric_key
        except Exception:
            pass
        return ""
    
    def _scan_translated_files(self, target_lang: dict) -> List[str]:
        """
        扫描翻译后的文件
        
        Args:
            target_lang: 目标语言信息
            
        Returns:
            List[str]: 文件路径列表
        """
        translated_files = []

        from scripts.core.game_adapters.registry import resource_adapter
        if resource_adapter(self.game_profile):
            from scripts.core.game_adapters.output_records import output_files
            return output_files(self.output_folder, target_lang["code"])

        if self.game_profile.get("format_adapter_id") == surviving_mars_csv.FORMAT_ADAPTER_ID:
            for root, _, files in os.walk(self.output_folder):
                for file in files:
                    file_path = os.path.join(root, file)
                    if file.lower().endswith(".csv") and surviving_mars_csv.is_table_file(file_path):
                        translated_files.append(file_path)
            return translated_files
        
        # 扫描localization文件夹
        loc_folder = self.game_profile.get("source_localization_folder", "localization")
        target_lang_key = target_lang.get("key", "l_english")
        
        # 构建目标语言文件夹路径
        target_lang_folder = target_lang_key[2:] if target_lang_key.startswith("l_") else target_lang_key
        
        loc_path = os.path.join(self.output_folder, loc_folder, target_lang_folder)
        
        if os.path.exists(loc_path):
            for root, _, files in os.walk(loc_path):
                for file in files:
                    if file.endswith('.yml'):
                        file_path = os.path.join(root, file)
                        translated_files.append(file_path)
        
        # 扫描customizable_localization文件夹（如果存在）
        cust_loc_path = os.path.join(self.output_folder, "customizable_localization", target_lang_folder)
        if os.path.exists(cust_loc_path):
            for root, _, files in os.walk(cust_loc_path):
                for file in files:
                    if file.endswith('.yml'):
                        file_path = os.path.join(root, file)
                        translated_files.append(file_path)
        
        return translated_files
    
    
    def _log_validation_levels_explanation(self):
        """输出验证级别说明，帮助用户理解不同级别的含义"""
        if self.game_id == "probably_stolen":
            from scripts.core.game_adapters.probably_stolen_syntax import SYNTAX_INSTRUCTIONS
            self.logger.info(SYNTAX_INSTRUCTIONS)
            return
        self.logger.info("\n" + "="*60)
        self.logger.info(i18n.t("validation_levels_explanation_title"))
        self.logger.info("="*60)
        
        self.logger.info("\n" + i18n.t("validation_levels_error_title"))
        self.logger.info(i18n.t("validation_levels_error_brackets"))
        self.logger.info(i18n.t("validation_levels_error_concept"))
        self.logger.info(i18n.t("validation_levels_error_variable"))
        self.logger.info(i18n.t("validation_levels_error_icon"))
        
        self.logger.info("\n" + i18n.t("validation_levels_warning_title"))
        self.logger.info(i18n.t("validation_levels_warning_space"))
        self.logger.info(i18n.t("validation_levels_warning_unknown"))
        self.logger.info(i18n.t("validation_levels_warning_unpaired"))
        self.logger.info(i18n.t("validation_levels_warning_color"))
        
        self.logger.info("\n" + i18n.t("validation_levels_info_title"))
        self.logger.info(i18n.t("validation_levels_info_tooltip"))
        self.logger.info(i18n.t("validation_levels_info_scope"))
        
        self.logger.info("\n" + "="*60)
    
    def _sanitize_content(self, content: str) -> str:
        """
        [Sanitizer] Propose common AI-format corrections without writing files.
        """
        if self.game_id == "probably_stolen":
            return content
        import re
        original_content = content
        
        # 1. 修复全角感叹号作为结束符 (#!#！ -> #!)
        content = content.replace("#!#！", "#!")
        content = content.replace("#！", "#!")
        
        # 2. 修复错误的换行符 (nn -> \n\n) - 仅在特定上下文中，避免误伤
        # Vic3 通常使用 \n 换行，但也支持 \n\n。AI 有时会把 \n\n 转义成 nn。
        # 我们可以保守地修复 quotes 内部的 nn? 暂时全局修复风险较大，仅修复显然的模式。
        # 观察用户案例: "...#!#!nn#variable..." -> "\n\n"
        content = content.replace("#!#!nn#", "#!#!\n\n#")
        content = content.replace("!nn#", "!\n\n#")
        
        # 3. 修复全角标点后紧接TAG缺少空格的问题 (虽然Vic3不一定强制，但好看)
        # content = re.sub(r'([。！？])#', r'\1 #', content) # 暂时不开启，避免破坏特定紧凑排版
        
        if content != original_content:
            self.logger.info(i18n.t("post_processing_sanitized_content"))
        
        return content

    def _resolve_source_file(self, target_file_path: str, target_lang: dict, source_lang: dict) -> Optional[Path]:
        if not self.source_root:
            return None

        target_path = Path(target_file_path)
        output_root = Path(self.output_folder).resolve()
        target_paradox = (target_lang.get("key", "") or "").replace("l_", "", 1)
        source_paradox = (source_lang.get("key", "") or "").replace("l_", "", 1)

        try:
            rel_parts = list(target_path.resolve().relative_to(output_root).parts)
        except Exception:
            rel_parts = list(target_path.parts)

        if self.game_profile.get("format_adapter_id") == surviving_mars_csv.FORMAT_ADAPTER_ID:
            candidate = self.source_root.joinpath(*rel_parts)
            if candidate.exists():
                return candidate
            expected_name = Path(rel_parts[-1]).name if rel_parts else target_path.name
            for found in self.source_root.rglob(expected_name):
                if found.name.lower() == expected_name.lower():
                    return found
            return None

        for index, part in enumerate(rel_parts[:-1]):
            if part.lower() == target_paradox.lower():
                rel_parts[index] = source_paradox

        import re
        rel_parts[-1] = re.sub(
            rf"(?P<prefix>[_\s])l_{re.escape(target_paradox)}(?=\.yml$)",
            rf"\g<prefix>l_{source_paradox}",
            rel_parts[-1],
            flags=re.IGNORECASE,
        )

        candidate = self.source_root.joinpath(*rel_parts)
        if candidate.exists():
            return candidate

        expected_name = Path(rel_parts[-1]).name
        for found in self.source_root.rglob(expected_name):
            if found.name.lower() == expected_name.lower():
                return found
        return None

    def _load_source_entries(self, target_file_path: str, target_lang: dict, source_lang: dict) -> Dict[str, str]:
        from scripts.core.game_adapters.registry import resource_adapter
        if resource_adapter(self.game_profile):
            from scripts.core.game_adapters.output_records import source_values
            return source_values(target_file_path)
        source_file = self._resolve_source_file(target_file_path, target_lang, source_lang)
        if not source_file:
            return {}
        try:
            if self.game_profile.get("format_adapter_id") == surviving_mars_csv.FORMAT_ADAPTER_ID:
                return {
                    entry.key: entry.value
                    for entry in surviving_mars_csv.entries(source_file, "Text")
                }
            return dict(parse_loc_file(source_file))
        except Exception as e:
            self.logger.warning(f"Failed to parse source file {source_file}: {e}")
            return {}

    def _lookup_source_value(self, source_entries: Dict[str, str], key: str) -> str:
        if key in source_entries:
            return source_entries[key]
        base_key = key.split(":")[0]
        if base_key in source_entries:
            return source_entries[base_key]
        return source_entries.get(f"{base_key}:0", "")

    def _validate_single_file(self, file_path: str, target_lang: dict, source_lang: dict, dynamic_valid_tags: Optional[List[str]] = None):
        """
        验证单个文件，均值并自动修复常见格式错误
        """
        try:
            # 读取文件内容
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # Generate a diagnostic proposal, but keep validation read-only.
            # Any mutation must go through the explicit, validated writeback
            # path so a scan cannot silently alter localization files.
            sanitized_content = self._sanitize_content(content)
            if sanitized_content != content:
                self.logger.info(
                    "Detected a sanitization candidate in %s; no file mutation was applied.",
                    os.path.basename(file_path),
                )

            source_entries = self._load_source_entries(file_path, target_lang, source_lang)
            parsed_entries, file_results = read_validation_entries(Path(file_path))
            self.parse_errors += len(file_results)
            if parsed_entries:
                for key, translatable_content, line_num in parsed_entries:
                    results = self.validator.validate_entry(
                        self.normalized_game_key,
                        key,
                        translatable_content,
                        line_num,
                        source_lang,
                        source_value=self._lookup_source_value(source_entries, key),
                        target_lang=target_lang.get("code"),
                        dynamic_valid_tags=dynamic_valid_tags
                    )
                    if results:
                        file_results.extend(results)
            elif not file_results:
                # Fallback for malformed files that the loc parser cannot parse.
                lines = content.split('\n')
                for line_num, line in enumerate(lines, 1):
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        continue
                    translatable_content = QuoteExtractor.extract_from_line(line)
                    if translatable_content:
                        results = self.validator.validate_game_text(
                            self.normalized_game_key,
                            translatable_content,
                            line_num,
                            source_lang,
                            target_lang=target_lang.get("code"),
                            dynamic_valid_tags=dynamic_valid_tags
                        )
                        if results:
                            file_results.extend(results)
            
            # 记录文件验证结果
            if file_results:
                self.validation_results[file_path] = file_results
                self.files_with_issues += 1
                
                # 统计问题数量
                for result in file_results:
                    if result.level == ValidationLevel.ERROR:
                        self.total_errors += 1
                    elif result.level == ValidationLevel.WARNING:
                        self.total_warnings += 1
                    elif result.level == ValidationLevel.INFO:
                        self.total_info += 1
            else:
                self.valid_files += 1
                
        except Exception as e:
            self.logger.warning("File validation failed for %s: %s", file_path, e)
            self.validation_failures += 1
            self.files_with_issues += 1
            self.total_errors += 1
            self.validation_results[file_path] = [ValidationResult(
                is_valid=False,
                level=ValidationLevel.ERROR,
                code="file_validation_failed",
                message="File validation could not complete.",
                details=type(e).__name__,
            )]

    def attach_results_to_proofreading_tracker(self, proofreading_tracker) -> None:
        """将验证结果合并写入校对进度追踪器的每个文件记录"""
        if not self.validation_results:
            return
        # 构建路径到结果的映射
        results_by_path = self.validation_results
        # 遍历追踪器的文件数据，匹配并写入摘要与详情
        for file_info in getattr(proofreading_tracker, 'files_data', []):
            dest_path = file_info.get('dest_path') or ""
            if not dest_path:
                continue
            results = results_by_path.get(dest_path)
            # 如果无法直接匹配，尝试通过文件名匹配（尽量减少误匹配）
            if results is None:
                filename = os.path.basename(dest_path)
                # 寻找第一个同名文件的结果
                for fp, rs in results_by_path.items():
                    if os.path.basename(fp) == filename:
                        results = rs
                        break
            if not results:
                continue

            # 统计摘要
            errors = sum(1 for r in results if r.level == ValidationLevel.ERROR)
            warnings = sum(1 for r in results if r.level == ValidationLevel.WARNING)
            info = sum(1 for r in results if r.level == ValidationLevel.INFO)
            
            # 添加验证级别说明到摘要中
            level_explanation = i18n.t("validation_csv_level_explanation")
            summary_text = f"Errors: {errors}, Warnings: {warnings}, Info: {info} | {level_explanation}"

            # 组装详情（多行）
            details_lines: List[str] = []
            
            # 在详情开头添加验证级别说明
            details_lines.append(i18n.t("validation_csv_details_header"))
            details_lines.append(i18n.t("validation_csv_details_error"))
            details_lines.append(i18n.t("validation_csv_details_warning"))
            details_lines.append(i18n.t("validation_csv_details_info"))
            details_lines.append("-" * 40)
            
            for r in results:
                level_text = r.level.value.upper()
                line_num = r.line_number if r.line_number is not None else "-"
                if r.details:
                    details_lines.append(f"L{line_num} | {level_text} | {r.message} | {r.details}")
                else:
                    details_lines.append(f"L{line_num} | {level_text} | {r.message}")
            details_text = "\n".join(details_lines)

            # 写入到校对追踪器的标准列
            file_info['proofreading_progress'] = summary_text
            file_info['proofreading_notes'] = details_text
    
    def _generate_validation_report(self, target_lang: dict):
        """
        生成验证报告CSV文件
        
        Args:
            target_lang: 目标语言信息
        """
        try:
            # 构建CSV文件路径
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            csv_filename = f"format_validation_report_{timestamp}.csv"
            csv_path = os.path.join(self.output_folder, csv_filename)
            
            # 写入CSV文件
            with open(csv_path, 'w', newline='', encoding='utf-8-sig') as csvfile:
                fieldnames = ['File', 'Line', 'Level', 'Message', 'Details', 'Text Sample']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                
                # 写入验证结果
                for file_path, results in self.validation_results.items():
                    filename = os.path.basename(file_path)
                    for result in results:
                        writer.writerow({
                            'File': filename,
                            'Line': result.line_number or 'N/A',
                            'Level': result.level.value.upper(),
                            'Message': result.message,
                            'Details': result.details or '',
                            'Text Sample': result.text_sample or ''
                        })
            
            self.logger.info(i18n.t("post_processing_csv_generated", path=os.path.basename(csv_path)))
            
        except Exception as e:
            self.logger.error(i18n.t("post_processing_csv_generation_failed", error=str(e)))
    
    def _log_validation_summary(self):
        """记录验证摘要到日志"""
        # 计算统计信息
        self.valid_files = self.total_files - self.files_with_issues
        
        # 输出摘要
        if self.files_with_issues == 0:
            self.logger.info(i18n.t("post_processing_no_issues"))
        else:
            self.logger.info(i18n.t("post_processing_summary", 
                                   valid_count=self.valid_files, 
                                   error_count=self.files_with_issues))
            
            # 输出详细问题列表
            self.logger.info(i18n.t("post_processing_issues_found"))
            
            file_index = 1
            for file_path, results in self.validation_results.items():
                filename = os.path.basename(file_path)
                
                # 按行号分组结果
                line_results = {}
                for result in results:
                    line_num = result.line_number or 0
                    if line_num not in line_results:
                        line_results[line_num] = []
                    line_results[line_num].append(result)
                
                # 输出每个文件的问题
                MAX_DETAILED_LOGS = 50
                output_count = 0
                
                # Sort line numbers for consistent output
                sorted_lines = sorted(line_results.keys())
                
                for line_num in sorted_lines:
                    if output_count >= MAX_DETAILED_LOGS:
                        break
                        
                    self.logger.info(i18n.t("post_processing_file_issue", 
                                           file_index=file_index, 
                                           filename=filename, 
                                           line_number=line_num))
                    
                    for result in line_results[line_num]:
                        if output_count >= MAX_DETAILED_LOGS:
                            break
                            
                        if result.details:
                            self.logger.info(i18n.t("post_processing_issue_details_with_details",
                                                   level=result.level.value.upper(),
                                                   message=result.message,
                                                   details=result.details))
                        else:
                            self.logger.info(i18n.t("post_processing_issue_details",
                                                   level=result.level.value.upper(),
                                                   message=result.message))
                        output_count += 1
                
                if output_count >= MAX_DETAILED_LOGS:
                    remaining = len(results) - output_count
                    if remaining > 0:
                        self.logger.warning(f"... and {remaining} more issues in {filename} omitted from log. Please check the CSV report for full details.")
                
                file_index += 1
    
    def get_validation_stats(self) -> Dict[str, int]:
        """
        获取验证统计信息
        
        Returns:
            Dict[str, int]: 统计信息字典
        """
        return {
            'total_files': self.total_files,
            'valid_files': self.valid_files,
            'files_with_issues': self.files_with_issues,
            'total_errors': self.total_errors,
            'total_warnings': self.total_warnings,
            'total_info': self.total_info
        }
