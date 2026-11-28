"""Nano gateway Chat compatibility: explicit SSE with usage, no no-tools parallel flag."""
from contextlib import asynccontextmanager
from pydantic_ai.models.openai import OpenAIChatModel

class NanoChatModel(OpenAIChatModel):
    def _nano_settings(self, settings, parameters):
        selected=dict(settings or {})
        if not self._get_tools(parameters):
            selected.pop('parallel_tool_calls',None)
        selected['openai_stream_include_usage']=True
        return selected

    async def request(self, messages, model_settings, model_request_parameters):
        async with self.request_stream(messages,model_settings,model_request_parameters) as stream:
            async for _ in stream:
                pass
            result=stream.get()
            if not result.usage.input_tokens and not result.usage.output_tokens:
                raise RuntimeError('Nano stream completed without token accounting')
            return result

    @asynccontextmanager
    async def request_stream(self, messages, model_settings, model_request_parameters, run_context=None):
        settings=self._nano_settings(model_settings,model_request_parameters)
        async with super().request_stream(messages,settings,model_request_parameters,run_context) as stream:
            yield stream
