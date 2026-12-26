import tempfile,canary
base=tempfile.mkdtemp()
ok,msg=canary.run(canary.unsandboxed,base); assert not ok and msg.startswith("LEAK"),msg
ok,msg=canary.run(lambda c:'exit 0\nCANARY {"read_host_file":false,"write_host_file":false,"reach_network":false}\n',base); assert ok,msg
ok,msg=canary.run(lambda c:"exit 1\nboom",base); assert not ok,msg
print("canary tests passed")
