def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- React Native app in TypeScript.
- Spacing and colors come from `src/theme.ts`; never hard-code them in screens.
- Every user-visible string goes through `t()` with a key in each `locales/*.json`.
""")
    repo.write("CLAUDE.md", r"""@AGENTS.md
""")
    repo.write(".gitignore", r"""node_modules/
""")
    repo.write("package.json", r"""{
  "name": "profile-app",
  "private": true,
  "dependencies": {
    "react": "19.0.0",
    "react-native": "0.79.0",
    "react-native-screens": "4.10.0"
  }
}
""")
    repo.write("src/theme.ts", r"""export const spacing = { small: 8, medium: 16, large: 24 };
export const colors = { text: '#1c1c1e', background: '#ffffff', accent: '#0a84ff' };
""")
    repo.write("src/i18n.ts", r"""import en from '../locales/en.json';

export function t(key: keyof typeof en): string {
  return en[key];
}
""")
    for language in ("en", "de", "fr", "uk"):
        repo.write(f"locales/{language}.json", f"""{{
  "profile.title": "Profile ({language})",
  "profile.edit": "Edit ({language})",
  "profile.logout": "Log out ({language})"
}}
""")
    repo.write("node_modules/react-native-screens/package.json", r"""{ "name": "react-native-screens", "version": "4.10.0", "main": "src/index.tsx" }
""")
    repo.write("node_modules/react-native-screens/src/index.tsx", r"""import React from 'react';
import { View, ViewProps } from 'react-native';

export function Screen(props: ViewProps) {
  return <View {...props} />;
}
""")
    repo.write("src/screens/ProfileScreen.tsx", r"""import React from 'react';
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
""")
    repo.commit("Add profile screen")
    repo.write("src/screens/ProfileScreen.tsx", r"""import React from 'react';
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
""")
