#!/usr/bin/env python3
"""Compatibility patch for the kvcs SDK inside the Qwen4 vLLM image.

The SDK's storage tier returns the base RequestOffloadingContext from
on_new_request. The vLLM build in vllm/vllm-openai:qwen4 reads the
receives_stores field of the subclass SecondaryTierRequestContext and the engine
dies on the first request (AttributeError in kv_offload/tiering/manager.py).
The patch returns the subclass when vLLM provides it; its default,
receives_stores=True, keeps new blocks cascading to the storage tier.
Results obtained with this image describe "SDK plus this patch", not the
officially supported combination.
"""
import pathlib
import re
import sysconfig

path = pathlib.Path(sysconfig.get_paths()["purelib"]) / "kvcs/integrations/vllm/tiering.py"
source = path.read_text()
pattern = re.compile(
    r"(    def on_new_request\(self, req_context: Any\) -> Any:\n)"
    r"        return offload_base\.RequestOffloadingContext\(\)\n")
source, count = pattern.subn(r"\1        return _tier_request_context()\n", source)
if count != 1:
    raise SystemExit(f"expected exactly one storage-tier on_new_request to patch, found {count}")
source += '''

def _tier_request_context():
    """vLLM's tiering manager reads receives_stores and policy on this object."""
    try:
        from vllm.v1.kv_offload.tiering.base import SecondaryTierRequestContext
    except ImportError:
        return offload_base.RequestOffloadingContext()
    return SecondaryTierRequestContext()
'''
path.write_text(source)
print("patched", path)
