    def edit_note(self, note_id: str, expected_rev: int, operation: str, text: str, old_text: Optional[str] = None, title: Optional[str] = None) -> Dict[str, Any]:
        args = {
            "note_id": note_id,
            "expected_rev": expected_rev,
            "operation": operation,
            "text": text,
            "operation_id": f"edit-{uuid.uuid4().hex[:12]}"
        }
        if title is not None:
            args["title"] = title
        if operation == "replace" and old_text is not None:
            args["old_text"] = old_text
        return self.call_tool("edit_note", args)

    def update_note(self, note_id: str, content: str, title: Optional[str] = None, folder_id: Optional[str] = None) -> Dict[str, Any]:
        note = self.get_note(note_id)
        cur_rev = note.get("rev", 1)
        res = self.edit_note(
            note_id=note_id,
            expected_rev=cur_rev,
            operation="replace_all",
            text=content,
            title=title
        )
        if folder_id:
            try:
                new_rev = res.get("note", {}).get("rev", cur_rev + 1)
                self.organize_note(note_id=note_id, expected_rev=new_rev, folder_id=folder_id)
            except Exception as e:
                print(f"Warning: organize_note for {note_id} returned {e}")
        return res