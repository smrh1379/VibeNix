"""Mock HTTP only, run with pinned Pydantic AI/httpx."""
import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import httpx
from openai import AsyncOpenAI
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.models import ModelRequestParameters
from pydantic_ai.messages import ModelRequest,UserPromptPart,ToolCallPart
from pydantic_ai.tools import ToolDefinition
from nano_chat_compat import NanoChatModel

class BudgetCompatTests(unittest.IsolatedAsyncioTestCase):
 async def exercise(self,tools=False,missing_usage=False):
  captured=[]
  def handler(req):
   body=json.loads(req.content);captured.append(body)
   delta={'role':'assistant','tool_calls':[{'index':0,'id':'call1','type':'function','function':{'name':'inspect','arguments':'{}'}}]} if tools else {'role':'assistant','content':'OK'}
   chunks=[{'id':'c','object':'chat.completion.chunk','created':1,'model':'gpt-5-nano','choices':[{'index':0,'delta':delta,'finish_reason':None}]},{'id':'c','object':'chat.completion.chunk','created':1,'model':'gpt-5-nano','choices':[{'index':0,'delta':{},'finish_reason':'tool_calls' if tools else 'stop'}]}]
   if not missing_usage:chunks.append({'id':'c','object':'chat.completion.chunk','created':1,'model':'gpt-5-nano','choices':[],'usage':{'prompt_tokens':10,'completion_tokens':3,'total_tokens':13}})
   return httpx.Response(200,headers={'content-type':'text/event-stream'},content=(''.join('data: '+json.dumps(x)+'\n\n' for x in chunks)+'data: [DONE]\n\n').encode())
  async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
   sdk=AsyncOpenAI(api_key='offline',base_url='https://offline.invalid/v1',http_client=http,max_retries=0)
   model=NanoChatModel('openai/gpt-5-nano',provider=OpenAIProvider(openai_client=sdk))
   params=ModelRequestParameters(function_tools=[ToolDefinition(name='inspect',parameters_json_schema={'type':'object','properties':{}})] if tools else [])
   settings={'max_tokens':32768,'parallel_tool_calls':False}
   result=await model.request([ModelRequest(parts=[UserPromptPart('offline')])],settings,params)
   self.assertEqual(settings,{'max_tokens':32768,'parallel_tool_calls':False})
   self.assertTrue(captured[0]['stream']);self.assertTrue(captured[0]['stream_options']['include_usage'])
   self.assertEqual(captured[0]['max_completion_tokens'],32768)
   self.assertEqual(result.usage.input_tokens,10);self.assertEqual(result.usage.output_tokens,3)
   return captured[0],result
 async def test_no_tools_omits_inapplicable_flag(self):
  body,result=await self.exercise();self.assertNotIn('parallel_tool_calls',body)
 async def test_tool_calls_keep_false_and_typed_result(self):
  body,result=await self.exercise(True);self.assertIs(body['parallel_tool_calls'],False);self.assertTrue(any(isinstance(x,ToolCallPart) for x in result.parts))
 async def test_unknown_usage_stops(self):
  with self.assertRaisesRegex(RuntimeError,'without token accounting'):await self.exercise(missing_usage=True)

if __name__=='__main__':unittest.main()
