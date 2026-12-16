    runner_script_local = os.path.join(os.path.dirname(__file__), "memos_remote_runner.py")
    if not os.path.exists(runner_script_local):
        raise FileNotFoundError(f"Remote memos runner script not found at {runner_script_local}")

    try:
        key_arg = f"-i {ssh_key}" if ssh_key else ""
        subprocess.check_call(f'scp {key_arg} "{tmp_json}" {ssh_user}@{ssh_host}:{remote_json}', shell=True)
        subprocess.check_call(f'scp {key_arg} "{runner_script_local}" {ssh_user}@{ssh_host}:{remote_script}', shell=True)
        
        cmd = f'ssh {key_arg} {ssh_user}@{ssh_host} "python3 {remote_script} --payload {remote_json} --db {remote_db} && rm -f {remote_json} {remote_script}"'
        subprocess.check_call(cmd, shell=True)
        print("Memos SSH synchronization completed successfully.")
    finally:
        if os.path.exists(tmp_json):
            os.remove(tmp_json)