"""Byte-level tokenizer described in the Blend project report."""
USER_ID = 256
ASSISTANT_ID = 257
EOS_ID = 258
VOCAB_SIZE = 259

def encode_text(text):
    return list(text.encode("utf-8"))

def decode_ids(ids):
    return bytes(int(i) for i in ids if int(i) < 256).decode("utf-8", errors="replace")

def encode_turn(user, assistant=None):
    ids = [USER_ID] + encode_text(user) + [ASSISTANT_ID]
    mask = [False] * len(ids)
    if assistant is not None:
        assistant_ids = encode_text(assistant) + [EOS_ID]
        ids += assistant_ids
        mask += [True] * len(assistant_ids)
    return ids, mask
