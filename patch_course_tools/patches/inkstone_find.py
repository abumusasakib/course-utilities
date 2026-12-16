    def list_notes(self, limit: int = 50) -> List[Dict[str, Any]]:
        res = self.call_tool("list_notes", {"limit": limit})
        return res.get("notes", []) if isinstance(res, dict) else []

    def get_note(self, note_id: str) -> Dict[str, Any]:
        return self.call_tool("read_note", {"note_id": note_id})

    def create_note(self, title: str, content: str, folder_id: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "title": title,
            "content": content,
            "operation_id": f"create-{uuid.uuid4().hex[:12]}"
        }
        if folder_id:
            args["folder_id"] = folder_id
        return self.call_tool("create_note", args)

    def edit_note(self, note_id: str, expected_rev: int, operation: str, text: str) -> Dict[str, Any]:
        args = {
            "note_id": note_id,
            "expected_rev": expected_rev,
            "operation": operation,
            "text": text,
            "operation_id": f"edit-{uuid.uuid4().hex[:12]}"
        }
        return self.call_tool("edit_note", args)