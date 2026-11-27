"""Opt-in nano HTTP observer. No network calls, retries, route changes or raw text logs.

attach(client, output_dir) adds an httpx async response hook to a caller-owned
client. The caller must explicitly choose this diagnostic condition. It is NOT
installed into the frozen benchmark. Bodies pass through unchanged; only a
bounded prefix is retained temporarily for envelope classification.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import uuid

MODEL = 'openai/gpt-5-nano'
CAPTURE_LIMIT = 65536
CONTENT_TYPES = {'application/json', 'text/event-stream', 'text/plain', 'text/html'}
JSON_KINDS = {dict:'object', list:'array', str:'string', int:'number', float:'number', bool:'boolean', type(None):'null'}


def envelope(prefix, complete):
    """Return fixed structural labels only; never response strings or dynamic keys."""
    stripped = prefix.lstrip()
    if not stripped:
        return {'kind':'empty' if complete else 'unclassified_prefix', 'capture_complete':complete}
    if stripped.startswith((b'data:', b'event:', b':')):
        return {'kind':'sse_like', 'capture_complete':complete,
                'data_marker_present':b'data:' in prefix, 'done_marker_present':b'data: [DONE]' in prefix}
    if stripped[:100].lower().startswith((b'<!doctype html', b'<html', b'<head', b'<body')):
        return {'kind':'html_like', 'capture_complete':complete}
    if complete:
        try:
            value = json.loads(prefix)
        except (ValueError, UnicodeError):
            return {'kind':'non_json_text_or_binary', 'capture_complete':True}
        result = {'kind':'json_'+JSON_KINDS.get(type(value),'other'), 'capture_complete':True}
        if isinstance(value,dict):
            result.update(choices_array=isinstance(value.get('choices'),list),
                          completion_object_marker=value.get('object')=='chat.completion',
                          error_field_present='error' in value, usage_field_present='usage' in value)
        return result
    return {'kind':'unclassified_prefix', 'capture_complete':False}


class Observation:
    def __init__(self, directory, status, content_type, request):
        self.directory = Path(directory)
        media = content_type.split(';',1)[0].strip().lower()
        self.record = {'schema':'nano-http-response-metadata.v1','diagnostic_id':uuid.uuid4().hex,
                       'request':request, 'http_status':int(status),
                       'content_type':media if media in CONTENT_TYPES else ('missing' if not media else 'other'),
                       'body_content_logged':False, 'capture_limit_bytes':CAPTURE_LIMIT}
        self.digest = hashlib.sha256()
        self.prefix = bytearray()
        self.size = 0
        self.finished = False

    def feed(self, chunk):
        self.digest.update(chunk)
        self.size += len(chunk)
        remaining = CAPTURE_LIMIT-len(self.prefix)
        if remaining>0:
            self.prefix.extend(chunk[:remaining])

    def finish(self, complete, stream_error=False):
        if self.finished:
            return
        record = {**self.record,'response_bytes_observed':self.size,'body_sha256':self.digest.hexdigest(),
                  'body_stream_complete':bool(complete),'stream_read_error':bool(stream_error),
                  'envelope':envelope(bytes(self.prefix),complete and self.size<=CAPTURE_LIMIT)}
        self.directory.mkdir(parents=True,exist_ok=True,mode=0o700)
        if self.directory.is_symlink():
            raise RuntimeError('Diagnostic directory cannot be a symlink')
        target = self.directory/(record['diagnostic_id']+'.json')
        fd,name = tempfile.mkstemp(prefix='.response-',suffix='.tmp',dir=self.directory)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                json.dump(record,f,sort_keys=True,indent=2);f.flush();os.fsync(f.fileno())
            os.replace(name,target)
        finally:
            Path(name).unlink(missing_ok=True)
        self.prefix.clear()
        self.finished = True


def request_metadata(request):
    # This observer never stores host/query/headers, prompt text or arbitrary models.
    if request.url.path!='/v1/chat/completions':
        return None
    try:
        body = request.content
    except Exception:
        return None
    if len(body)>1048576:
        return None
    try:
        data = json.loads(body)
    except (ValueError,UnicodeError):
        return None
    if not isinstance(data,dict) or data.get('model')!=MODEL:
        return None
    return {'path':'/v1/chat/completions','model':MODEL,
            'stream':data.get('stream') if type(data.get('stream')) is bool else None,
            'max_completion_tokens':data.get('max_completion_tokens') if type(data.get('max_completion_tokens')) is int else None,
            'parallel_tool_calls':data.get('parallel_tool_calls') if type(data.get('parallel_tool_calls')) is bool else None}


def attach(client, output_dir):
    """Attach once to an explicitly supplied httpx.AsyncClient; no default activation."""
    import httpx
    if getattr(client,'_nano_response_observer_attached',False):
        raise RuntimeError('Nano observer already attached')

    class ObservedStream(httpx.AsyncByteStream):
        def __init__(self, original, observation):
            self.original=original;self.observation=observation

        async def __aiter__(self):
            try:
                async for chunk in self.original:
                    self.observation.feed(chunk)
                    yield chunk
            except BaseException:
                self.observation.finish(False,True)
                raise
            else:
                self.observation.finish(True)

        async def aclose(self):
            try:
                await self.original.aclose()
            finally:
                self.observation.finish(False)

    async def on_response(response):
        meta=request_metadata(response.request)
        if meta is None:
            return
        observation=Observation(output_dir,response.status_code,response.headers.get('content-type',''),meta)
        if response.is_stream_consumed:
            observation.feed(response.content);observation.finish(True)
        else:
            response.stream=ObservedStream(response.stream,observation)

    client.event_hooks.setdefault('response',[]).append(on_response)
    client._nano_response_observer_attached=True


def record_parser_outcome(output_dir, accepted, exception_type=None):
    """Optional separate metadata; caller retains/rethrows original parser exception."""
    allowed={'UnexpectedModelBehavior','ModelHTTPError','ValidationError','APIConnectionError'}
    directory=Path(output_dir);directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    row={'schema':'nano-parser-outcome.v1','accepted':bool(accepted),
         'exception_type':exception_type if exception_type in allowed else ('other' if exception_type else None)}
    fd,name=tempfile.mkstemp(prefix='parser-',suffix='.json',dir=directory)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(row,f)
