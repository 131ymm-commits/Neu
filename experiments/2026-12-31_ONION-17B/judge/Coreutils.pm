package Coreutils;
# Подмена движка проверок GNU coreutils: таблица случаев та же, но случаи не запускаются, а записываются по одному в строке JSON.
# Что пишется: команда, входные файлы, ожидаемые вывод, ошибки и код. Байты — в base64. Куда — файл из переменной CASES.
use strict;
use warnings;
use JSON::PP;
use MIME::Base64 qw(encode_base64);
use Exporter;
our @ISA = qw(Exporter);
our @EXPORT = qw(run_tests triple_test getlimits);

my %before = %ENV;
my $json = JSON::PP->new->canonical->ascii;

sub bytes
{
  my ($text) = @_;
  utf8::encode($text) if utf8::is_utf8($text) && !utf8::downgrade($text, 1);
  return encode_base64($text, '');
}

sub quoted
{
  my ($name) = @_;
  $name =~ s/'/'\\''/g;
  return "'$name'";
}

sub getlimits()
{
  open my $from, '-|', 'getlimits' or die "getlimits: $!\n";
  my %limits = map { chomp; split /=/, $_, 2 } <$from>;
  return \%limits;
}

# Каждый случай с одним входным файлом повторяется с файлом на входе (.r) и через канал (.p).
sub triple_test($)
{
  my ($tests) = @_;
  my @all;
  foreach my $test (@$tests)
    {
      push @all, $test;
      my ($name, @specs) = @$test;
      my @in = grep { ref $_ && defined $_->{IN} } @specs;
      next if @in != 1;
      my @args = grep { !ref $_ } @specs;
      my @rest = grep { ref $_ && !defined $_->{IN} } @specs;
      push @all, ["$name.r", @args, '<', {IN => $in[0]{IN}}, @rest];
      push @all, ["$name.p", @args, {IN_PIPE => $in[0]{IN}}, @rest];
    }
  return @all;
}

sub run_tests ($$$$$)
{
  my ($table, $program, $tests) = @_;
  my $name = ref $program ? $$program : $program;
  my %env = map { $_ => $ENV{$_} } grep { !defined $before{$_} || $before{$_} ne $ENV{$_} } keys %ENV;
  my @gone = grep { !defined $ENV{$_} } keys %before;
  open my $out, '>>', $ENV{CASES} or die "$ENV{CASES}: $!\n";
  foreach my $test (@$tests)
    {
      my ($id, @specs) = @$test;
      my %case = (table => $table, prog => $name, id => $id, env => {%env}, gone => [sort @gone], exit => 0, subst => {});
      my ($number, @args, %files, %place) = (1);
      my ($set, $pipe) = ('', '');
      foreach my $spec (@specs)
        {
          if (!ref $spec) { push @args, $spec; next }
          my ($kind, $value) = %$spec;
          if ($kind eq 'EXIT') { $case{exit} = $value + 0 }
          elsif ($kind =~ /^(OUT|ERR)_SUBST$/) { $case{subst}{$1} = $value }
          elsif ($kind eq 'ENV') { $set = "$value " }
          elsif ($kind eq 'ENV_DEL') { push @{$case{gone}}, $value }
          elsif ($kind !~ /^(IN|IN_PIPE|AUX|OUT|ERR)$/) { $case{unsupported} = $kind }
          else
            {
              my ($file, $inside) = ref $value ? %$value : ("$id." . $number++, $value);
              if (!defined $inside) { $case{unsupported} = "$kind: готовый файл"; next }
              $place{$kind} = $file;
              if ($kind eq 'OUT' || $kind eq 'ERR') { $case{lc $kind} = bytes($inside) }
              else { $files{$file} = bytes($inside) }
              push @args, quoted($file) if $kind eq 'IN';
              $pipe = 'cat ' . quoted($file) . ' | ' if $kind eq 'IN_PIPE';
            }
        }
      foreach my $arg (@args)
        {
          $arg =~ s/\@$_\@/$place{$_}/g foreach grep { defined $place{$_} } qw(AUX OUT ERR);
        }
      $case{files} = \%files;
      $case{$_} //= '' foreach qw(out err);
      $case{before} = bytes($pipe . $set . (ref $program ? 'env -- ' : ''));
      $case{args} = bytes(join ' ', @args);
      print $out $json->encode(\%case), "\n";
    }
  close $out;
  return 0;
}

1;
