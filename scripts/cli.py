"""房语AI 脚本的中文帮助、参数错误及终端编码。"""
from __future__ import annotations

import argparse
import sys


def configure_streams() -> None:
    """终端及管道统一输出中文，不受系统默认编码影响。"""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')


class ChineseHelpFormatter(argparse.HelpFormatter):
    def _format_usage(self, usage, actions, groups, prefix=None):
        return super()._format_usage(usage, actions, groups, '用法：' if prefix is None else prefix)


class ChineseArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('formatter_class', ChineseHelpFormatter)
        kwargs.setdefault('add_help', False)
        super().__init__(*args, **kwargs)
        self._positionals.title = '位置参数'
        self._optionals.title = '可选参数'
        self.add_argument('-h', '--help', action='help', help='显示帮助信息并退出')

    def error(self, message):
        translations = {
            'the following arguments are required:': '缺少必填参数：',
            'unrecognized arguments:': '无法识别的参数：',
            'invalid choice:': '不支持的选项：',
            'choose from': '可选值为',
            'argument ': '参数 ',
            'expected one argument': '需要提供一个值',
            'ignored explicit argument': '不接受附加值',
            'not allowed with argument': '不能与此参数同时使用：',
        }
        for original, localized in translations.items():
            message = message.replace(original, localized)
        self.print_usage(sys.stderr)
        self.exit(2, f'{self.prog}：参数错误：{message}\n')
