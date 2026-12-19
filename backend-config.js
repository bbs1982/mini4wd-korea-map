// 서버(Supabase) 연결 설정입니다. SERVER.md를 보고 두 값을 채우세요.
// 비어 있으면 후기·게시판·제보 등이 이 기기에만 저장되는 로컬 모드로 동작합니다.
// anon public 키는 브라우저에 공개되는 키라 여기에 넣어도 됩니다.
// service_role 키는 절대 여기에 넣지 마세요. 그 키는 모든 권한을 가집니다.
window.MC_BACKEND = {
  supabaseUrl: '',      // 예: 'https://abcdefghijkl.supabase.co'
  supabaseAnonKey: ''   // Supabase 대시보드 Settings > API > anon public 키
};
