#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Opt-in network check for drift in recorded primary-source quotations."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import runpy
import sys
from threading import Thread
from queue import Empty, Queue
from time import monotonic
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 8 * 1024 * 1024


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {'script', 'style', 'head'}:
            self.skip += 1
        elif not self.skip and tag in {'br', 'p', 'div', 'li', 'td', 'tr', 'section', 'article'}:
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if self.skip and tag in {'script', 'style', 'head'}:
            self.skip -= 1
        elif not self.skip and tag in {'p', 'div', 'li', 'td', 'tr', 'section', 'article'}:
            self.parts.append(' ')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


TOTAL_SECONDS = 60


class _SameHostRedirect(HTTPRedirectHandler):
    def __init__(self, same_host):
        self.same_host = same_host

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        newurl = urljoin(req.full_url, newurl)
        if not self.same_host(newurl):
            raise ValueError('redirect must stay on the original HTTPS host')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(request, redirect, timeout):
    # Avoid environment-configured proxies; only the recorded primary host is contacted.
    return build_opener(ProxyHandler({}), redirect).open(request, timeout=timeout)


def fetch_source(url, allowed, *, deadline=None, transport=_open, clock=monotonic):
    if not allowed(url):
        raise ValueError('URL is not an allowed primary source')
    host = urlsplit(url).hostname
    deadline = clock() + 15 if deadline is None else deadline

    def budget():
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError('total source-check deadline exceeded')
        return remaining

    def same_host(candidate):
        return allowed(candidate) and urlsplit(candidate).hostname == host

    def receive():
        request = Request(url, headers={'User-Agent': 'revision-source-recheck/1.0'})
        with transport(request, _SameHostRedirect(same_host), min(15, budget())) as response:
            if not same_host(response.geturl()):
                raise ValueError('response URL must stay on the original HTTPS host')
            media = response.headers.get_content_type()
            if media not in {'text/html', 'text/plain', 'application/xhtml+xml'}:
                raise ValueError(f'{media}: source requires manual inspection')
            data = bytearray()
            while True:
                budget()
                block = response.read(min(65536, MAX_BYTES + 1 - len(data)))
                if not block:
                    break
                data.extend(block)
                if len(data) > MAX_BYTES:
                    raise ValueError('source exceeds size limit; inspect manually')
            text = data.decode(response.headers.get_content_charset() or 'utf-8')
            if media == 'text/plain':
                return text
            parser = _Text()
            parser.feed(text)
            parser.close()
            return ''.join(parser.parts)

    # urllib's timeout is per socket operation, not a wall-clock deadline. The
    # CLI can terminate even if DNS, redirects or a drip-fed body are blocked.
    result = Queue(maxsize=1)
    def worker():
        try:
            result.put((receive(), None))
        except Exception as exc:
            result.put((None, exc))

    wait = budget()
    Thread(target=worker, daemon=True).start()
    try:
        text, failure = result.get(timeout=wait)
    except Empty as exc:
        raise TimeoutError('total source-check deadline exceeded') from exc
    budget()
    if failure is not None:
        raise failure
    return text


def check_quotes(ledgers, host_map, allowed_url, fetch=None, *, total_seconds=TOTAL_SECONDS, clock=monotonic):
    """Return deterministic diagnostics; the injected fetcher returns source text."""
    findings, cache = [], {}
    deadline = clock() + total_seconds
    for qid, ledger in sorted(ledgers.items()):
        for section in ('basis', 'pending_amendments'):
            for index, item in enumerate(ledger.get(section, ()), 1):
                if item.get('verified') == 'memory':
                    continue
                key = (item['type'], item['source_url'])
                if key not in cache:
                    if clock() >= deadline:
                        return findings + ['총 조회 시간 초과 — 남은 출처는 확인하지 못했습니다']
                    try:
                        def allowed(url):
                            return allowed_url(url, host_map[item['type']])
                        url = item['source_url']
                        text = fetch(url, allowed) if fetch is not None else fetch_source(url, allowed, deadline=deadline, clock=clock)
                        cache[key] = ' '.join(text.split()), None
                    except (OSError, LookupError, ValueError) as exc:
                        cache[key] = None, str(exc)
                actual, error = cache[key]
                if error is not None:
                    findings.append(f'{qid} {section}[{index}]: 조회 실패 — {error}')
                elif ' '.join(item['quote'].split()) not in actual:
                    findings.append(f'{qid} {section}[{index}]: 발췌 불일치 — 원문 재확인 필요')
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question', nargs='?', help='optionally check just one ledger')
    parser.add_argument('--fetch', action='store_true', help='explicitly allow real HTTPS requests')
    args = parser.parse_args(argv)
    if not args.fetch:
        parser.error('network is off unless explicitly enabled with --fetch')
    api = runpy.run_path(str(Path(__file__).with_name('validate_revised.py')))
    ledgers, errors = api['load_overlay'](ROOT)
    sys.stdout.reconfigure(encoding='utf-8')
    if errors:
        print('\n'.join(errors))
        return 1
    if args.question:
        if args.question not in ledgers:
            parser.error('unknown question ID')
        ledgers = {args.question: ledgers[args.question]}
    hosts = api['read_json'](ROOT / 'revised' / 'basis-hosts.json')
    findings = check_quotes(ledgers, hosts, api['allowed_url'])
    print('\n'.join(findings) if findings else '발췌 불일치 없음(재개정·판례 변경의 부재를 증명하지 않음)')
    return int(bool(findings))


if __name__ == '__main__':
    sys.exit(main())
