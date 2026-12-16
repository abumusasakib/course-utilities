    def list_notes(self, limit: int = 50, fetch_all: bool = True) -> List[Dict[str, Any]]:
        notes = []
        cursor = None
        while True:
            args = {"limit": min(limit, 50)}
            if cursor:
                args["cursor"] = cursor
            res = self.call_tool("list_notes", args)
            if isinstance(res, dict):
                batch = res.get("notes", [])
                notes.extend(batch)
                cursor = res.get("next_cursor")
                if not fetch_all or not cursor or (limit and len(notes) >= limit):
                    break
            else:
                break
        return notes[:limit] if limit and not fetch_all else notes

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

    def edit_note(self, note_id: str, expected_rev: int, operation: str, text: str, old_text: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "note_id": note_id,
            "expected_rev": expected_rev,
            "operation": operation,
            "text": text,
            "operation_id": f"edit-{uuid.uuid4().hex[:12]}"
        }
        if operation == "replace" and old_text is not None:
            args["old_text"] = old_text
        return self.call_tool("edit_note", args)

    def update_note(self, note_id: str, content: str, title: Optional[str] = None, folder_id: Optional[str] = None) -> Dict[str, Any]:
        note = self.get_note(note_id)
        cur_rev = note.get("rev", 1)
        old_content = note.get("content", "")
        res = self.edit_note(
            note_id=note_id,
            expected_rev=cur_rev,
            operation="replace",
            text=content,
            old_text=old_content
        )
        if folder_id:
            try:
                new_rev = res.get("note", {}).get("rev", cur_rev + 1)
                self.organize_note(note_id=note_id, expected_rev=new_rev, folder_id=folder_id)
            except Exception as e:
                print(f"Warning: organize_note for {note_id} returned {e}")
        return res