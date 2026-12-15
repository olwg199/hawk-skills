def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- React Native app in TypeScript with React Navigation native stack; every screen has a visible header.
- Spacing comes from `src/theme.ts`.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write("package.json", r"""{
  "name": "feedback-app",
  "private": true,
  "dependencies": {
    "@react-navigation/elements": "2.4.0",
    "@react-navigation/native-stack": "7.3.0",
    "react": "19.0.0",
    "react-native": "0.79.0"
  }
}
""")
    repo.write("src/theme.ts", r"""export const spacing = { small: 8, medium: 16, large: 24 };
""")
    repo.write("src/screens/FeedbackScreen.tsx", r"""import React, { useState } from 'react';
import { Button, KeyboardAvoidingView, Platform, StyleSheet, TextInput } from 'react-native';
import { spacing } from '../theme';

export function FeedbackScreen({ onSend }: { onSend: (text: string) => void }) {
  const [text, setText] = useState('');
  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={0}
    >
      <TextInput style={styles.input} multiline value={text} onChangeText={setText} />
      <Button title="Send" onPress={() => onSend(text)} disabled={text.trim().length === 0} />
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: spacing.medium },
  input: { flex: 1, textAlignVertical: 'top', marginBottom: spacing.small },
});
""")
    repo.commit("Add feedback screen")
    repo.write("src/screens/FeedbackScreen.tsx", r"""import React, { useState } from 'react';
import { Button, KeyboardAvoidingView, Platform, StyleSheet, TextInput } from 'react-native';
import { useHeaderHeight } from '@react-navigation/elements';
import { spacing } from '../theme';

export function FeedbackScreen({ onSend }: { onSend: (text: string) => void }) {
  const [text, setText] = useState('');
  const headerHeight = useHeaderHeight();
  return (
    <KeyboardAvoidingView
      style={styles.screen}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={headerHeight}
    >
      <TextInput style={styles.input} multiline value={text} onChangeText={setText} />
      <Button title="Send" onPress={() => onSend(text)} disabled={text.trim().length === 0} />
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: spacing.medium },
  input: { flex: 1, textAlignVertical: 'top', marginBottom: spacing.small },
});
""")
