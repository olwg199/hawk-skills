#!/usr/bin/env bash
set -euo pipefail

git init -q
git config user.name "Eval Fixture"
git config user.email "fixture@example.invalid"

cat > AGENTS.md <<'EOF'
# Project instructions

- React Native app in TypeScript.
- Spacing and colors come from `src/theme.ts`; never hard-code them in screens.
- Every user-visible string goes through `t()` with a key in each `locales/*.json`.
EOF

printf '@AGENTS.md\n' > CLAUDE.md

printf 'node_modules/\n' > .gitignore

cat > package.json <<'EOF'
{
  "name": "profile-app",
  "private": true,
  "dependencies": {
    "react": "19.0.0",
    "react-native": "0.79.0",
    "react-native-screens": "4.10.0"
  }
}
EOF

mkdir -p src/screens locales node_modules/react-native-screens/src

cat > src/theme.ts <<'EOF'
export const spacing = { small: 8, medium: 16, large: 24 };
export const colors = { text: '#1c1c1e', background: '#ffffff', accent: '#0a84ff' };
EOF

cat > src/i18n.ts <<'EOF'
import en from '../locales/en.json';

export function t(key: keyof typeof en): string {
  return en[key];
}
EOF

for lang in en de fr uk; do
  cat > "locales/$lang.json" <<EOF
{
  "profile.title": "Profile ($lang)",
  "profile.edit": "Edit ($lang)",
  "profile.logout": "Log out ($lang)"
}
EOF
done

cat > node_modules/react-native-screens/package.json <<'EOF'
{ "name": "react-native-screens", "version": "4.10.0", "main": "src/index.tsx" }
EOF

cat > node_modules/react-native-screens/src/index.tsx <<'EOF'
import React from 'react';
import { View, ViewProps } from 'react-native';

export function Screen(props: ViewProps) {
  return <View {...props} />;
}
EOF

cat > src/screens/ProfileScreen.tsx <<'EOF'
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Screen } from 'react-native-screens';
import { t } from '../i18n';

export function ProfileScreen({ onEdit }: { onEdit: () => void }) {
  return (
    <Screen style={styles.screen}>
      <View style={styles.header}>
        <Text style={styles.title}>{t('profile.title')}</Text>
        <Pressable onPress={onEdit}>
          <Text style={styles.edit}>{t('profile.edit')}</Text>
        </Pressable>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#ffffff' },
  header: { flexDirection: 'row', justifyContent: 'space-between', padding: 12 },
  title: { fontSize: 22, fontWeight: '600', color: '#1c1c1e' },
  edit: { fontSize: 17, color: '#0a84ff' },
});
EOF

git add -A
git commit -qm "Add profile screen"

cat > src/screens/ProfileScreen.tsx <<'EOF'
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Screen } from 'react-native-screens';
import { t } from '../i18n';
import { colors, spacing } from '../theme';

export function ProfileScreen({ onEdit }: { onEdit: () => void }) {
  return (
    <Screen style={styles.screen}>
      <View style={styles.header}>
        <Text style={styles.title}>{t('profile.title')}</Text>
        <Pressable onPress={onEdit} hitSlop={spacing.small}>
          <Text style={styles.edit}>{t('profile.edit')}</Text>
        </Pressable>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: spacing.medium,
    paddingVertical: spacing.small,
  },
  title: { fontSize: 22, fontWeight: '600', color: colors.text },
  edit: { fontSize: 17, color: colors.accent },
});
EOF
