import { Tabs } from 'expo-router/js-tabs';
import { useClaims, useMe } from '@/api/queries';
import { TabBar, type Tab } from '@/components/TabBar';
import { useTheme } from '@/theme/ThemeProvider';
import { useWide } from '@/theme/wide';

export default function TabsLayout() {
  const { colors } = useTheme();
  const wide = useWide();
  const me = useMe().data;
  const requests = useClaims('giver', 'open').items.filter((claim) => claim.state === 'awaiting_giver');
  const tabs: Tab[] = [
    { name: 'index', label: 'tab.near', icon: 'near' },
    { name: 'dates', label: 'tab.dates', icon: 'dates', badge: requests.length },
    { name: 'give', label: 'tab.give', icon: 'give' },
    { name: 'messages', label: 'tab.chat', icon: 'chat', badge: me?.unread_messages },
    { name: 'me', label: 'tab.me', icon: 'me', badge: me?.unread_notices },
  ];
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        sceneStyle: { backgroundColor: colors.ground },
        // First in the reading direction: on the right in Arabic.
        tabBarPosition: wide ? 'left' : 'bottom',
      }}
      tabBar={({ state, navigateToTab }) => (
        <TabBar
          rail={wide}
          tabs={tabs}
          current={state.routes[state.index].name}
          onPress={(name) => {
            const route = state.routes.find((item) => item.name === name);
            if (route) navigateToTab(route.key);
          }}
        />
      )}
    >
      {/* Only tabs declared here exist for the navigator. */}
      {tabs.map((tab) => (
        <Tabs.Screen key={tab.name} name={tab.name} />
      ))}
    </Tabs>
  );
}
