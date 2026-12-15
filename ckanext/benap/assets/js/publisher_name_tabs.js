/*
 * use with publisher_name_tabs.html template
 *
 *  on fieldset: data-module="publisher-name-tabs"
 *
 */

ckan.module('publisher-name-tabs', function ($) {
  return {
    initialize: function () {
      const $module = this.el;
      const $links = $module.find('.publisher-name-tabs .nav-link');
      const $panes = $module.find('.publisher-name-tab-pane');
      const $fullName = $module.find('input[name="publisher_full_name"]');
      const $first = $module.find('input[name="publisher_firstname"]');
      const $last = $module.find('input[name="publisher_surname"]');

      function activate($link, $pane) {
        $links.removeClass('active');
        $panes.hide();
        $link.addClass('active');
        $pane.show();
      }

      // initial state: entity tab when only the full name is filled in
      const hasPerson = !!($first.val() || $last.val());
      if ($fullName.val() && !hasPerson) {
        activate($links.eq(1), $module.find('#publisher-name-entity'));
      } else {
        activate($links.eq(0), $module.find('#publisher-name-person'));
      }

      $links.on('click', function (e) {
        e.preventDefault();
        activate($(this), $module.find($(this).attr('href')));
      });
    }
  };
});
