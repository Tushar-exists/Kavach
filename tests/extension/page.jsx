// A message box made with each of the editors that AI sites are built on. `#quill` picks one.
import { registerPlainText } from "@lexical/plain-text";
import { $getRoot, COMMAND_PRIORITY_HIGH, createEditor, KEY_ENTER_COMMAND } from "lexical";
import { baseKeymap, splitBlock } from "prosemirror-commands";
import { keymap } from "prosemirror-keymap";
import { schema } from "prosemirror-schema-basic";
import { EditorState } from "prosemirror-state";
import { EditorView } from "prosemirror-view";
import Quill from "quill";
import { useState } from "react";
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";

const root = document.getElementById("root");
window.sent = []; // what the site would send. window.model() is what its editor holds

function button(label, send) {
  const made = document.createElement("button");
  made.textContent = "Send";
  made.setAttribute("aria-label", label);
  made.onclick = send;
  document.body.append(made);
}

function prosemirror(newLine) {
  const all = () => view.state.doc.content.size;
  window.model = () => view.state.doc.textBetween(0, all(), "\n", "\n");
  const send = () => {
    window.sent.push(window.model());
    view.dispatch(view.state.tr.delete(0, all()));
    return true;
  };
  const plugins = [keymap({ Enter: send, "Shift-Enter": newLine }), keymap(baseKeymap)];
  const view = new EditorView(root, { state: EditorState.create({ schema, plugins }) });
  button("Send prompt", send);
}

function lineBreak(state, dispatch) {
  dispatch(state.tr.replaceSelectionWith(schema.nodes.hard_break.create()));
  return true;
}

function quill() {
  window.model = () => editor.getText().trimEnd();
  const send = () => {
    window.sent.push(window.model());
    editor.setText("");
  };
  const keyboard = { bindings: { send: { key: "Enter", handler: send } } };
  const editor = new Quill(root, { modules: { toolbar: false, keyboard } });
  button("Send message", send);
}

function lexical() {
  root.contentEditable = "true";
  const editor = createEditor({ onError: (error) => { throw error; } });
  editor.setRootElement(root);
  registerPlainText(editor);
  window.model = () => editor.getEditorState().read(() => $getRoot().getTextContent());
  const send = () => {
    window.sent.push(window.model());
    editor.update(() => $getRoot().clear());
  };
  const onEnter = (event) => {
    if (event.shiftKey) return false;
    event.preventDefault();
    send();
    return true;
  };
  editor.registerCommand(KEY_ENTER_COMMAND, onEnter, COMMAND_PRIORITY_HIGH);
  button("Submit message", send);
}

function Textarea() {
  const [text, setText] = useState("");
  window.model = () => text;
  const send = (event) => {
    event.preventDefault();
    window.sent.push(text);
    setText("");
  };
  return (
    <form onSubmit={send}>
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => event.key === "Enter" && !event.shiftKey && send(event)}
      />
      <button type="submit">Send</button>
    </form>
  );
}

({
  "prosemirror-paragraphs": () => prosemirror(splitBlock),
  "prosemirror-breaks": () => prosemirror(lineBreak),
  quill,
  lexical,
  textarea: () => flushSync(() => createRoot(root).render(<Textarea />)),
})[location.hash.slice(1)]();
